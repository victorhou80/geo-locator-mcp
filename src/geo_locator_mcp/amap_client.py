"""Amap (Gaode) Web Service POI search client."""

from __future__ import annotations

import os
from typing import Any

import httpx

from .coords import convert_coordinates, map_links

AMAP_TEXT_URL = "https://restapi.amap.com/v3/place/text"
AMAP_AROUND_URL = "https://restapi.amap.com/v3/place/around"


def get_amap_key() -> str:
    return os.getenv("AMAP_KEY", "").strip()


async def amap_search_poi(
    keywords: str,
    city: str = "北京",
    location: tuple[float, float] | None = None,
    input_crs: str = "WGS84",
    radius_m: int = 1000,
    offset: int = 15,
    key: str | None = None,
) -> dict[str, Any]:
    api_key = (key or get_amap_key()).strip()
    if not api_key:
        raise RuntimeError(
            "AMAP_KEY is not set. Apply for an Amap Web Service Key "
            "at https://console.amap.com/dev/key/app and set AMAP_KEY in .env or MCP env."
        )

    params: dict[str, Any] = {
        "key": api_key,
        "keywords": keywords,
        "offset": max(1, min(offset, 25)),
        "page": 1,
        "extensions": "base",
    }
    if location is not None:
        glat, glng = convert_coordinates(location[0], location[1], input_crs, "GCJ02")
        url = AMAP_AROUND_URL
        params["location"] = f"{glng:.6f},{glat:.6f}"
        params["radius"] = max(50, min(radius_m, 10000))
    else:
        url = AMAP_TEXT_URL
        params["city"] = city
        params["citylimit"] = "true"

    timeout = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()

    if data.get("status") != "1":
        raise RuntimeError(
            f"Amap API error (infocode={data.get('infocode')}): {data.get('info')}"
        )

    items: list[dict[str, Any]] = []
    for row in data.get("pois", []):
        loc_str = row.get("location", "")
        if "," not in loc_str:
            continue
        glng_s, glat_s = loc_str.split(",", 1)
        glat, glng = float(glat_s), float(glng_s)
        wlat, wlng = convert_coordinates(glat, glng, "GCJ02", "WGS84")
        blat, blng = convert_coordinates(glat, glng, "GCJ02", "BD09")
        items.append(
            {
                "name": row.get("name", ""),
                "id": row.get("id", ""),
                "type": row.get("type", ""),
                "address": row.get("address", ""),
                "adname": row.get("adname", ""),
                "coords": {
                    "gcj02": {"lat": round(glat, 6), "lng": round(glng, 6)},
                    "wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)},
                    "bd09": {"lat": round(blat, 6), "lng": round(blng, 6)},
                },
                "links": map_links(glat, glng, "GCJ02"),
            }
        )

    return {"provider": "amap", "count": len(items), "items": items}
