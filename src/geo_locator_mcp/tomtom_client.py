"""TomTom Search API v2 client (global WGS-84)."""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import quote

import httpx

from .coords import convert_coordinates, map_links

TOMTOM_SEARCH_BASE = "https://api.tomtom.com/search/2/search"


def get_tomtom_key() -> str:
    return os.getenv("TOMTOM_API_KEY", "").strip()


async def tomtom_search_poi(
    query: str,
    location: tuple[float, float] | None = None,
    input_crs: str = "WGS84",
    radius_m: int = 2000,
    limit: int = 15,
    key: str | None = None,
) -> dict[str, Any]:
    api_key = (key or get_tomtom_key()).strip()
    if not api_key:
        raise RuntimeError(
            "TOMTOM_API_KEY is not set. Create a key at https://developer.tomtom.com/ and set TOMTOM_API_KEY."
        )

    url = f"{TOMTOM_SEARCH_BASE}/{quote(query.strip(), safe='')}.json"
    params: dict[str, Any] = {
        "key": api_key,
        "limit": max(1, min(limit, 20)),
        "language": "zh-CN",
    }
    if location is not None:
        wlat, wlng = convert_coordinates(location[0], location[1], input_crs, "WGS84")
        params["lat"] = f"{wlat:.6f}"
        params["lon"] = f"{wlng:.6f}"
        params["radius"] = max(50, min(radius_m, 50000))

    timeout = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()

    items: list[dict[str, Any]] = []
    for row in data.get("results", []) or []:
        pos = row.get("position") or {}
        if "lat" not in pos or "lon" not in pos:
            continue
        wlat, wlng = float(pos["lat"]), float(pos["lon"])
        poi = row.get("poi") or {}
        addr = row.get("address") or {}
        glat, glng = convert_coordinates(wlat, wlng, "WGS84", "GCJ02")
        blat, blng = convert_coordinates(wlat, wlng, "WGS84", "BD09")
        items.append(
            {
                "name": poi.get("name") or addr.get("freeformAddress", ""),
                "id": row.get("id", ""),
                "address": addr.get("freeformAddress", ""),
                "type": row.get("type", ""),
                "coords": {
                    "wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)},
                    "gcj02": {"lat": round(glat, 6), "lng": round(glng, 6)},
                    "bd09": {"lat": round(blat, 6), "lng": round(blng, 6)},
                },
                "links": map_links(wlat, wlng, "WGS84"),
            }
        )

    return {"provider": "tomtom", "count": len(items), "items": items}
