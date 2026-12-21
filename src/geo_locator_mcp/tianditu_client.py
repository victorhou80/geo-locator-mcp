"""Tianditu (天地图, China National Geospatial Platform) POI search client."""

from __future__ import annotations

import json
import os
from typing import Any

import httpx

from .coords import convert_coordinates, map_links

TIANDITU_SEARCH_URL = "https://api.tianditu.gov.cn/v2/search"


def get_tianditu_key() -> str:
    return os.getenv("TIANDITU_KEY", "").strip()


async def tianditu_search_poi(
    keyword: str,
    location: tuple[float, float] | None = None,
    input_crs: str = "WGS84",
    radius_m: int = 2000,
    count: int = 15,
    key: str | None = None,
) -> dict[str, Any]:
    """Search POIs via Tianditu v2 Search API (CGCS2000 / WGS-84 compatible)."""
    api_key = (key or get_tianditu_key()).strip()
    if not api_key:
        raise RuntimeError(
            "TIANDITU_KEY is not set. Apply at https://console.tianditu.gov.cn/api/key "
            "and set TIANDITU_KEY in .env or MCP env."
        )

    post_data: dict[str, Any] = {
        "keyWord": keyword,
        "level": 12,
        "start": 0,
        "count": max(1, min(count, 20)),
        "queryType": 1,
    }
    if location is not None:
        wlat, wlng = convert_coordinates(location[0], location[1], input_crs, "WGS84")
        post_data["queryType"] = 3  # Radius search
        post_data["pointLonlat"] = f"{wlng:.6f},{wlat:.6f}"
        post_data["queryRadius"] = max(100, min(radius_m, 10000))
    else:
        post_data["mapBound"] = "73.0,18.0,135.0,54.0"

    params = {
        "postStr": json.dumps(post_data, ensure_ascii=False),
        "type": "query",
        "tk": api_key,
    }
    timeout = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        resp = await client.get(TIANDITU_SEARCH_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    items: list[dict[str, Any]] = []
    for row in data.get("pois", []) or []:
        lonlat = row.get("lonlat", "")
        if " " not in lonlat and "," not in lonlat:
            continue
        sep = "," if "," in lonlat else " "
        parts = [p.strip() for p in lonlat.split(sep, 1)]
        wlng, wlat = float(parts[0]), float(parts[1])
        glat, glng = convert_coordinates(wlat, wlng, "WGS84", "GCJ02")
        blat, blng = convert_coordinates(wlat, wlng, "WGS84", "BD09")
        items.append(
            {
                "name": row.get("name", ""),
                "id": row.get("hotPointID", ""),
                "address": row.get("address", ""),
                "phone": row.get("phone", ""),
                "coords": {
                    "wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)},
                    "gcj02": {"lat": round(glat, 6), "lng": round(glng, 6)},
                    "bd09": {"lat": round(blat, 6), "lng": round(blng, 6)},
                },
                "links": map_links(wlat, wlng, "WGS84"),
            }
        )

    return {"provider": "tianditu", "count": len(items), "items": items}
