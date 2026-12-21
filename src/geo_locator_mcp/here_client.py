"""HERE Geocoding & Search v1 Discover API client (global WGS-84)."""

from __future__ import annotations

import os
from typing import Any

import httpx

from .coords import convert_coordinates, map_links

HERE_DISCOVER_URL = "https://discover.search.hereapi.com/v1/discover"
HERE_GEOCODE_URL = "https://geocode.search.hereapi.com/v1/geocode"


def get_here_key() -> str:
    return os.getenv("HERE_API_KEY", "").strip()


async def here_search_poi(
    query: str,
    location: tuple[float, float] | None = None,
    input_crs: str = "WGS84",
    limit: int = 15,
    key: str | None = None,
) -> dict[str, Any]:
    api_key = (key or get_here_key()).strip()
    if not api_key:
        raise RuntimeError(
            "HERE_API_KEY is not set. Create a key at https://platform.here.com/ and set HERE_API_KEY."
        )

    params: dict[str, Any] = {
        "q": query,
        "apiKey": api_key,
        "limit": max(1, min(limit, 20)),
        "lang": "zh-CN",
    }
    if location is not None:
        wlat, wlng = convert_coordinates(location[0], location[1], input_crs, "WGS84")
        params["at"] = f"{wlat:.6f},{wlng:.6f}"
        url = HERE_DISCOVER_URL
    else:
        url = HERE_GEOCODE_URL

    timeout = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()

    items: list[dict[str, Any]] = []
    for row in data.get("items", []) or []:
        pos = row.get("position") or {}
        if "lat" not in pos or "lng" not in pos:
            continue
        wlat, wlng = float(pos["lat"]), float(pos["lng"])
        glat, glng = convert_coordinates(wlat, wlng, "WGS84", "GCJ02")
        blat, blng = convert_coordinates(wlat, wlng, "WGS84", "BD09")
        items.append(
            {
                "name": row.get("title", ""),
                "id": row.get("id", ""),
                "address": (row.get("address") or {}).get("label", ""),
                "result_type": row.get("resultType", ""),
                "coords": {
                    "wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)},
                    "gcj02": {"lat": round(glat, 6), "lng": round(glng, 6)},
                    "bd09": {"lat": round(blat, 6), "lng": round(blng, 6)},
                },
                "links": map_links(wlat, wlng, "WGS84"),
            }
        )

    return {"provider": "here", "count": len(items), "items": items}
