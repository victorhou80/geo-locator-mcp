"""Google Maps Places/Geocoding & Street View Static API client."""

from __future__ import annotations

import io
import os
import time
from typing import Any

import httpx
from PIL import Image

from .baidu_client import build_contact_sheet, get_output_dir
from .coords import convert_coordinates, map_links

GOOGLE_TEXTSEARCH_URL = "https://maps.googleapis.com/maps/api/place/textsearch/json"
GOOGLE_NEARBY_URL = "https://maps.googleapis.com/maps/api/place/nearbysearch/json"
GOOGLE_STREETVIEW_URL = "https://maps.googleapis.com/maps/api/streetview"
GOOGLE_STREETVIEW_META_URL = "https://maps.googleapis.com/maps/api/streetview/metadata"


def get_google_key() -> str:
    return os.getenv("GOOGLE_MAPS_API_KEY", "").strip()


async def google_search_poi(
    query: str,
    region: str = "",
    location: tuple[float, float] | None = None,
    input_crs: str = "WGS84",
    radius_m: int = 1000,
    limit: int = 15,
    key: str | None = None,
) -> dict[str, Any]:
    api_key = (key or get_google_key()).strip()
    if not api_key:
        raise RuntimeError(
            "GOOGLE_MAPS_API_KEY is not set. Create a key at "
            "https://console.cloud.google.com/google/maps-apis/ and set GOOGLE_MAPS_API_KEY."
        )

    if location is not None:
        wlat, wlng = convert_coordinates(location[0], location[1], input_crs, "WGS84")
        url = GOOGLE_NEARBY_URL
        params: dict[str, Any] = {
            "key": api_key,
            "location": f"{wlat:.6f},{wlng:.6f}",
            "radius": max(50, min(radius_m, 50000)),
            "keyword": query,
            "language": "zh-CN",
        }
    else:
        url = GOOGLE_TEXTSEARCH_URL
        full_q = f"{region} {query}".strip() if region else query
        params = {"key": api_key, "query": full_q, "language": "zh-CN"}

    timeout = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()

    status = data.get("status")
    if status not in {"OK", "ZERO_RESULTS"}:
        raise RuntimeError(
            f"Google Places API error (status={status}): {data.get('error_message', '')}"
        )

    items: list[dict[str, Any]] = []
    for row in (data.get("results") or [])[: max(1, min(limit, 20))]:
        loc = ((row.get("geometry") or {}).get("location")) or {}
        if "lat" not in loc or "lng" not in loc:
            continue
        wlat, wlng = float(loc["lat"]), float(loc["lng"])
        glat, glng = convert_coordinates(wlat, wlng, "WGS84", "GCJ02")
        blat, blng = convert_coordinates(wlat, wlng, "WGS84", "BD09")
        items.append(
            {
                "name": row.get("name", ""),
                "place_id": row.get("place_id", ""),
                "address": row.get("formatted_address") or row.get("vicinity", ""),
                "types": row.get("types", []),
                "coords": {
                    "wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)},
                    "gcj02": {"lat": round(glat, 6), "lng": round(glng, 6)},
                    "bd09": {"lat": round(blat, 6), "lng": round(blng, 6)},
                },
                "links": map_links(wlat, wlng, "WGS84"),
            }
        )

    return {"provider": "google", "count": len(items), "items": items}


async def fetch_google_streetview_views(
    lat: float,
    lng: float,
    input_crs: str = "WGS84",
    headings: list[int] | None = None,
    pitch: int = 0,
    fov: int = 90,
    width: int = 640,
    height: int = 400,
    label: str = "candidate",
    key: str | None = None,
) -> dict[str, Any]:
    api_key = (key or get_google_key()).strip()
    if not api_key:
        raise RuntimeError(
            "GOOGLE_MAPS_API_KEY is not set. Enable Street View Static API and set GOOGLE_MAPS_API_KEY."
        )

    wlat, wlng = convert_coordinates(lat, lng, input_crs, "WGS84")
    angles = [int(h) % 360 for h in (headings or [0, 90, 180, 270])][:8]
    w = max(200, min(int(width), 640))
    h = max(150, min(int(height), 640))
    fov_c = max(10, min(int(fov), 120))
    pitch_c = max(-90, min(int(pitch), 90))

    timeout = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        meta_resp = await client.get(
            GOOGLE_STREETVIEW_META_URL,
            params={"location": f"{wlat:.6f},{wlng:.6f}", "key": api_key},
        )
        meta_resp.raise_for_status()
        meta = meta_resp.json()
        if meta.get("status") != "OK":
            return {
                "provider": "google_streetview",
                "coords": {"wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)}},
                "links": map_links(wlat, wlng, "WGS84"),
                "metadata": meta,
                "shots": [],
                "contact_sheet": None,
                "errors": [f"No Google Street View coverage (status={meta.get('status')})"],
            }

        out_dir = get_output_dir()
        ts = time.strftime("%Y%m%d_%H%M%S")
        safe_label = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in label)[:32] or "point"

        saved_files: list[dict[str, Any]] = []
        pil_shots: list[tuple[int, Image.Image]] = []
        errors: list[str] = []

        for heading in angles:
            params = {
                "size": f"{w}x{h}",
                "location": f"{wlat:.6f},{wlng:.6f}",
                "heading": heading,
                "pitch": pitch_c,
                "fov": fov_c,
                "key": api_key,
            }
            try:
                resp = await client.get(GOOGLE_STREETVIEW_URL, params=params)
                if resp.status_code != 200 or "image" not in (resp.headers.get("content-type") or "").lower():
                    errors.append(f"heading={heading}: HTTP {resp.status_code}")
                    continue
                img = Image.open(io.BytesIO(resp.content)).convert("RGB")
                file_path = out_dir / f"{safe_label}_gsv_{ts}_h{heading:03d}.jpg"
                img.save(file_path, "JPEG", quality=92)
                pil_shots.append((heading, img))
                saved_files.append({"heading": heading, "path": str(file_path), "bytes": len(resp.content)})
            except Exception as exc:
                errors.append(f"heading={heading}: {exc}")

    contact_sheet_path: str | None = None
    if pil_shots:
        sheet_path = out_dir / f"{safe_label}_gsv_{ts}_grid.jpg"
        title = f"{safe_label} [Google Street View] | WGS84=({wlat:.5f}, {wlng:.5f})"
        build_contact_sheet(pil_shots, title, sheet_path)
        contact_sheet_path = str(sheet_path)

    return {
        "provider": "google_streetview",
        "coords": {"wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)}},
        "metadata": meta,
        "links": map_links(wlat, wlng, "WGS84"),
        "shots": saved_files,
        "contact_sheet": contact_sheet_path,
        "errors": errors,
    }
