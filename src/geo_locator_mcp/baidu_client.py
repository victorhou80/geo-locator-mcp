"""Baidu Maps Web Service & Panorama Static v2 client."""

from __future__ import annotations

import io
import math
import os
import time
from pathlib import Path
from typing import Any

import httpx
from PIL import Image, ImageDraw, ImageFont

from .coords import convert_coordinates, map_links

BAIDU_PLACE_SEARCH_URL = "https://api.map.baidu.com/place/v2/search"
BAIDU_PANORAMA_URL = "https://api.map.baidu.com/panorama/v2"
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parents[2] / "outputs"


def get_baidu_ak() -> str:
    return os.getenv("BAIDU_MAPS_AK", "").strip()


def get_output_dir() -> Path:
    custom = os.getenv("GEO_LOCATOR_OUTPUT_DIR", "").strip()
    out = Path(custom) if custom else DEFAULT_OUTPUT_DIR
    out.mkdir(parents=True, exist_ok=True)
    return out


async def baidu_search_poi(
    query: str,
    region: str = "北京市",
    location: tuple[float, float] | None = None,
    input_crs: str = "WGS84",
    radius_m: int = 1000,
    page_size: int = 15,
    ak: str | None = None,
) -> dict[str, Any]:
    key = (ak or get_baidu_ak()).strip()
    if not key:
        raise RuntimeError(
            "BAIDU_MAPS_AK is not set. Apply for a free Baidu Maps Web Service AK "
            "at https://lbsyun.baidu.com/apiconsole/key and set BAIDU_MAPS_AK in .env or MCP env."
        )

    params: dict[str, Any] = {
        "query": query,
        "output": "json",
        "ak": key,
        "page_size": max(1, min(page_size, 20)),
        "scope": 2,
    }
    if location is not None:
        blat, blng = convert_coordinates(location[0], location[1], input_crs, "BD09")
        params["location"] = f"{blat:.6f},{blng:.6f}"
        params["radius"] = max(50, min(radius_m, 10000))
    else:
        params["region"] = region
        params["city_limit"] = "true"

    timeout = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        resp = await client.get(BAIDU_PLACE_SEARCH_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    if data.get("status") != 0:
        raise RuntimeError(
            f"Baidu Place API error (status={data.get('status')}): {data.get('message')}"
        )

    items: list[dict[str, Any]] = []
    for row in data.get("results", []):
        loc = row.get("location") or {}
        if "lat" not in loc or "lng" not in loc:
            continue
        blat, blng = float(loc["lat"]), float(loc["lng"])
        wlat, wlng = convert_coordinates(blat, blng, "BD09", "WGS84")
        glat, glng = convert_coordinates(blat, blng, "BD09", "GCJ02")
        items.append(
            {
                "name": row.get("name", ""),
                "uid": row.get("uid", ""),
                "address": row.get("address", ""),
                "area": row.get("area", ""),
                "tag": (row.get("detail_info") or {}).get("tag", ""),
                "coords": {
                    "bd09": {"lat": round(blat, 6), "lng": round(blng, 6)},
                    "gcj02": {"lat": round(glat, 6), "lng": round(glng, 6)},
                    "wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)},
                },
                "links": map_links(blat, blng, "BD09"),
            }
        )

    return {"provider": "baidu", "count": len(items), "items": items}


def build_contact_sheet(
    shots: list[tuple[int, Image.Image]],
    title: str,
    save_path: Path,
) -> Path:
    """Stitch multiple heading images into a clean labeled grid contact sheet."""
    if not shots:
        raise ValueError("No shots to stitch.")

    cols = 2 if len(shots) > 1 else 1
    rows = math.ceil(len(shots) / cols)
    cell_w, cell_h = shots[0][1].size
    pad = 16
    header_h = 44
    label_h = 28

    canvas_w = cols * cell_w + (cols + 1) * pad
    canvas_h = header_h + rows * (cell_h + label_h + pad) + pad
    sheet = Image.new("RGB", (canvas_w, canvas_h), (24, 26, 32))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()

    draw.text((pad, 14), title, fill=(240, 244, 250), font=font)

    for idx, (heading, img) in enumerate(shots):
        r = idx // cols
        c = idx % cols
        x = pad + c * (cell_w + pad)
        y = header_h + r * (cell_h + label_h + pad)
        if img.size != (cell_w, cell_h):
            img = img.resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        sheet.paste(img.convert("RGB"), (x, y))
        draw.rectangle([x, y + cell_h, x + cell_w, y + cell_h + label_h], fill=(38, 42, 52))
        draw.text((x + 10, y + cell_h + 7), f"Heading: {heading} deg", fill=(235, 240, 250), font=font)

    save_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(save_path, "JPEG", quality=92)
    return save_path


def _parse_panorama_response(resp: httpx.Response, heading: int) -> bytes:
    """Validate Baidu Panorama v2 response bytes or raise informative error."""
    ctype = (resp.headers.get("content-type") or "").lower()
    content = resp.content
    if "json" in ctype or (content[:1] == b"{" and content[-1:] == b"}"):
        try:
            payload = resp.json()
        except Exception:
            payload = {"raw": content.decode("utf-8", errors="replace")[:200]}
        raise RuntimeError(
            f"Baidu Panorama API returned error at heading={heading}: {payload}"
        )
    if resp.status_code != 200 or len(content) < 512:
        raise RuntimeError(
            f"Unexpected panorama response (HTTP {resp.status_code}, {len(content)} bytes, content-type={ctype})"
        )
    return content


async def fetch_baidu_panorama_views(
    lat: float,
    lng: float,
    input_crs: str = "WGS84",
    headings: list[int] | None = None,
    pitch: int = 0,
    fov: int = 90,
    width: int = 640,
    height: int = 400,
    label: str = "candidate",
    ak: str | None = None,
) -> dict[str, Any]:
    """Fetch 1 or more static Baidu Panorama shots and save a contact sheet."""
    key = (ak or get_baidu_ak()).strip()
    if not key:
        raise RuntimeError(
            "BAIDU_MAPS_AK is not set. Apply for a Baidu Maps AK with Panorama Static API "
            "permission at https://lbsyun.baidu.com/apiconsole/key and set BAIDU_MAPS_AK."
        )

    blat, blng = convert_coordinates(lat, lng, input_crs, "BD09")
    wlat, wlng = convert_coordinates(lat, lng, input_crs, "WGS84")
    angles = headings if headings else [0, 90, 180, 270]
    angles = [int(h) % 360 for h in angles][:8]

    w = max(200, min(int(width), 1024))
    h = max(150, min(int(height), 512))
    fov_c = max(10, min(int(fov), 360))
    pitch_c = max(-90, min(int(pitch), 90))

    out_dir = get_output_dir()
    ts = time.strftime("%Y%m%d_%H%M%S")
    safe_label = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in label)[:32] or "point"

    saved_files: list[dict[str, Any]] = []
    pil_shots: list[tuple[int, Image.Image]] = []
    errors: list[str] = []

    timeout = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        for heading in angles:
            params = {
                "ak": key,
                "width": w,
                "height": h,
                "location": f"{blng:.6f},{blat:.6f}",
                "heading": heading,
                "pitch": pitch_c,
                "fov": fov_c,
            }
            try:
                resp = await client.get(BAIDU_PANORAMA_URL, params=params)
                img_bytes = _parse_panorama_response(resp, heading)
                img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
                file_path = out_dir / f"{safe_label}_{ts}_h{heading:03d}.jpg"
                img.save(file_path, "JPEG", quality=92)
                pil_shots.append((heading, img))
                saved_files.append({"heading": heading, "path": str(file_path), "bytes": len(img_bytes)})
            except Exception as exc:
                errors.append(f"heading={heading}: {exc}")

    contact_sheet_path: str | None = None
    if pil_shots:
        sheet_path = out_dir / f"{safe_label}_{ts}_grid.jpg"
        title = f"{safe_label} | BD09=({blat:.5f}, {blng:.5f}) | WGS84=({wlat:.5f}, {wlng:.5f})"
        build_contact_sheet(pil_shots, title, sheet_path)
        contact_sheet_path = str(sheet_path)

    return {
        "coords": {
            "bd09": {"lat": round(blat, 6), "lng": round(blng, 6)},
            "wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)},
        },
        "links": map_links(blat, blng, "BD09"),
        "shots": saved_files,
        "contact_sheet": contact_sheet_path,
        "errors": errors,
    }
