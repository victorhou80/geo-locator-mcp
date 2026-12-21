"""KartaView API v2.0 client (global open-source street imagery, works WITHOUT API key)."""

from __future__ import annotations

import io
import os
import time
from typing import Any

import httpx
from PIL import Image, ImageStat

from .baidu_client import build_contact_sheet, get_output_dir
from .coords import convert_coordinates, map_links

KARTAVIEW_PHOTO_URL = "https://api.kartaview.org/2.0/photo/"


def _is_usable_photo(img: Image.Image, raw_bytes: int) -> bool:
    """Filter out tiny placeholders and solid-color corrupted frames (e.g. all-green)."""
    if raw_bytes < 15_000:
        return False
    stat = ImageStat.Stat(img)
    return max(stat.stddev) >= 12.0


async def fetch_kartaview_views(
    lat: float,
    lng: float,
    input_crs: str = "WGS84",
    radius_m: int = 120,
    limit: int = 4,
    label: str = "candidate",
) -> dict[str, Any]:
    """Fetch nearby crowd-sourced street-level photos from KartaView v2.0 (free, no key)."""
    wlat, wlng = convert_coordinates(lat, lng, input_crs, "WGS84")
    params = {
        "lat": f"{wlat:.6f}",
        "lng": f"{wlng:.6f}",
        "radius": max(20, min(int(radius_m), 1000)),
        "orderBy": "id",
        "orderDirection": "desc",
        "itemsPerPage": max(limit * 2, 8),
    }

    timeout = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
    out_dir = get_output_dir()
    ts = time.strftime("%Y%m%d_%H%M%S")
    safe_label = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in label)[:32] or "point"

    saved_files: list[dict[str, Any]] = []
    pil_shots: list[tuple[int, Image.Image]] = []
    errors: list[str] = []

    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        resp = await client.get(KARTAVIEW_PHOTO_URL, params=params)
        resp.raise_for_status()
        payload = resp.json()
        rows = ((payload.get("result") or {}).get("data")) or []

        for row in rows:
            if len(saved_files) >= limit:
                break
            candidates = [
                row.get("imageLthUrl"),
                row.get("imageThUrl"),
                row.get("fileurlLTh"),
                row.get("fileurlTh"),
                row.get("imageProcUrl"),
            ]
            candidates = [u for u in candidates if u and "{{sizeprefix}}" not in u]
            if not candidates:
                continue
            angle = int(round(float(row.get("heading") or 0))) % 360
            fetched = False
            last_err = ""
            for img_url in candidates:
                try:
                    img_resp = await client.get(img_url)
                    if img_resp.status_code != 200 or len(img_resp.content) < 15_000:
                        last_err = f"HTTP {img_resp.status_code} ({len(img_resp.content)}B)"
                        continue
                    img = Image.open(io.BytesIO(img_resp.content)).convert("RGB")
                    if not _is_usable_photo(img, len(img_resp.content)):
                        last_err = "Filtered corrupted/low-variance frame"
                        continue
                    img.thumbnail((640, 480), Image.Resampling.LANCZOS)
                    idx = len(saved_files)
                    file_path = out_dir / f"{safe_label}_kv_{ts}_{idx}_h{angle:03d}.jpg"
                    img.save(file_path, "JPEG", quality=92)
                    pil_shots.append((angle, img))
                    saved_files.append(
                        {
                            "id": row.get("id"),
                            "heading": angle,
                            "captured_at": row.get("shotDate"),
                            "path": str(file_path),
                            "bytes": len(img_resp.content),
                        }
                    )
                    fetched = True
                    break
                except Exception as exc:
                    last_err = f"{type(exc).__name__}: {exc}"
            if not fetched:
                errors.append(f"photo={row.get('id')}: {last_err}")

    contact_sheet_path: str | None = None
    if pil_shots:
        sheet_path = out_dir / f"{safe_label}_kv_{ts}_grid.jpg"
        title = f"{safe_label} [KartaView] | WGS84=({wlat:.5f}, {wlng:.5f})"
        build_contact_sheet(pil_shots, title, sheet_path)
        contact_sheet_path = str(sheet_path)

    return {
        "provider": "kartaview",
        "coords": {"wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)}},
        "links": map_links(wlat, wlng, "WGS84"),
        "shots": saved_files,
        "contact_sheet": contact_sheet_path,
        "errors": errors,
    }
