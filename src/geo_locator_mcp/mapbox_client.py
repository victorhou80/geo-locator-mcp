"""Mapbox Geocoding v6 API client (global WGS-84)."""

from __future__ import annotations

import os
from typing import Any

import httpx

from .coords import convert_coordinates, map_links

MAPBOX_FORWARD_URL = "https://api.mapbox.com/search/geocode/v6/forward"


def get_mapbox_token() -> str:
    return os.getenv("MAPBOX_TOKEN", "").strip()


async def mapbox_search_poi(
    query: str,
    location: tuple[float, float] | None = None,
    input_crs: str = "WGS84",
    limit: int = 10,
    token: str | None = None,
) -> dict[str, Any]:
    tok = (token or get_mapbox_token()).strip()
    if not tok:
        raise RuntimeError(
            "MAPBOX_TOKEN is not set. Create a token at https://account.mapbox.com/access-tokens/ "
            "and set MAPBOX_TOKEN in .env or MCP env."
        )

    params: dict[str, Any] = {
        "q": query,
        "access_token": tok,
        "limit": max(1, min(limit, 10)),
        "language": "zh,en",
    }
    if location is not None:
        wlat, wlng = convert_coordinates(location[0], location[1], input_crs, "WGS84")
        params["proximity"] = f"{wlng:.6f},{wlat:.6f}"

    timeout = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        resp = await client.get(MAPBOX_FORWARD_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    items: list[dict[str, Any]] = []
    for feat in data.get("features", []) or []:
        coords = ((feat.get("geometry") or {}).get("coordinates")) or []
        if len(coords) != 2:
            continue
        wlng, wlat = float(coords[0]), float(coords[1])
        props = feat.get("properties") or {}
        glat, glng = convert_coordinates(wlat, wlng, "WGS84", "GCJ02")
        blat, blng = convert_coordinates(wlat, wlng, "WGS84", "BD09")
        items.append(
            {
                "name": props.get("name", ""),
                "full_address": props.get("full_address", ""),
                "feature_type": props.get("feature_type", ""),
                "coords": {
                    "wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)},
                    "gcj02": {"lat": round(glat, 6), "lng": round(glng, 6)},
                    "bd09": {"lat": round(blat, 6), "lng": round(blng, 6)},
                },
                "links": map_links(wlat, wlng, "WGS84"),
            }
        )

    return {"provider": "mapbox", "count": len(items), "items": items}
