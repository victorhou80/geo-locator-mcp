"""Mapillary Graph API global open-source street-level imagery client."""

from __future__ import annotations

import io
import math
import os
import time
from typing import Any

import httpx
from PIL import Image

from .baidu_client import build_contact_sheet, get_output_dir
from .coords import convert_coordinates, map_links

MAPILLARY_IMAGES_URL = "https://graph.mapillary.com/images"


def get_mapillary_token() -> str:
    return os.getenv("MAPILLARY_TOKEN", "").strip()


async def fetch_mapillary_views(
    lat: float,
    lng: float,
    input_crs: str = "WGS84",
    radius_m: int = 80,
    limit: int = 4,
    label: str = "candidate",
    token: str | None = None,
) -> dict[str, Any]:
    tok = (token or get_mapillary_token()).strip()
    if not tok:
        raise RuntimeError(
            "MAPILLARY_TOKEN is not set. Register a free client token at "
            "https://www.mapillary.com/dashboard/developers and set MAPILLARY_TOKEN."
        )

    wlat, wlng = convert_coordinates(lat, lng, input_crs, "WGS84")
    # Approximate degree delta from radius_m
    dlat = max(20, min(radius_m, 500)) / 111320.0
    dlng = dlat / max(math.cos(math.radians(wlat)), 0.1)
    bbox = f"{wlng - dlng:.6f},{wlat - dlat:.6f},{wlng + dlng:.6f},{wlat + dlat:.6f}"

    params = {
        "access_token": tok,
        "fields": "id,thumb_1024_url,compass_angle,captured_at,computed_geometry",
        "bbox": bbox,
        "limit": max(1, min(limit, 8)),
    }

    timeout = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
    out_dir = get_output_dir()
    ts = time.strftime("%Y%m%d_%H%M%S")
    safe_label = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in label)[:32] or "point"

    saved_files: list[dict[str, Any]] = []
    pil_shots: list[tuple[int, Image.Image]] = []
    errors: list[str] = []

    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        resp = await client.get(MAPILLARY_IMAGES_URL, params=params)
        resp.raise_for_status()
        data = resp.json()
        rows = data.get("data", []) or []

        for idx, row in enumerate(rows[:limit]):
            thumb = row.get("thumb_1024_url")
            if not thumb:
                continue
            angle = int(round(float(row.get("compass_angle") or 0))) % 360
            try:
                img_resp = await client.get(thumb)
                img_resp.raise_for_status()
                img = Image.open(io.BytesIO(img_resp.content)).convert("RGB")
                img.thumbnail((640, 480), Image.Resampling.LANCZOS)
                file_path = out_dir / f"{safe_label}_mpl_{ts}_{idx}_h{angle:03d}.jpg"
                img.save(file_path, "JPEG", quality=92)
                pil_shots.append((angle, img))
                saved_files.append(
                    {
                        "id": row.get("id"),
                        "heading": angle,
                        "captured_at": row.get("captured_at"),
                        "path": str(file_path),
                        "bytes": len(img_resp.content),
                    }
                )
            except Exception as exc:
                errors.append(f"image={row.get('id')}: {exc}")

    contact_sheet_path: str | None = None
    if pil_shots:
        sheet_path = out_dir / f"{safe_label}_mpl_{ts}_grid.jpg"
        title = f"{safe_label} [Mapillary] | WGS84=({wlat:.5f}, {wlng:.5f})"
        build_contact_sheet(pil_shots, title, sheet_path)
        contact_sheet_path = str(sheet_path)

    return {
        "provider": "mapillary",
        "coords": {"wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)}},
        "links": map_links(wlat, wlng, "WGS84"),
        "shots": saved_files,
        "contact_sheet": contact_sheet_path,
        "errors": errors,
    }
