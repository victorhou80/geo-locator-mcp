"""Foursquare Places API v3 client (global WGS-84 POIs)."""

from __future__ import annotations

import os
from typing import Any

import httpx

from .coords import convert_coordinates, map_links

FSQ_SEARCH_URL = "https://api.foursquare.com/v3/places/search"


def get_foursquare_key() -> str:
    return os.getenv("FOURSQUARE_API_KEY", "").strip()


async def foursquare_search_poi(
    query: str,
    location: tuple[float, float] | None = None,
    input_crs: str = "WGS84",
    radius_m: int = 2000,
    limit: int = 15,
    key: str | None = None,
) -> dict[str, Any]:
    api_key = (key or get_foursquare_key()).strip()
    if not api_key:
        raise RuntimeError(
            "FOURSQUARE_API_KEY is not set. Create a key at https://location.foursquare.com/developer/ "
            "and set FOURSQUARE_API_KEY."
        )

    params: dict[str, Any] = {
        "query": query,
        "limit": max(1, min(limit, 25)),
    }
    if location is not None:
        wlat, wlng = convert_coordinates(location[0], location[1], input_crs, "WGS84")
        params["ll"] = f"{wlat:.6f},{wlng:.6f}"
        params["radius"] = max(50, min(radius_m, 100000))

    headers = {"Authorization": api_key, "accept": "application/json"}
    timeout = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
    async with httpx.AsyncClient(timeout=timeout, headers=headers, follow_redirects=True) as client:
        resp = await client.get(FSQ_SEARCH_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    items: list[dict[str, Any]] = []
    for row in data.get("results", []) or []:
        geo = (row.get("geocodes") or {}).get("main") or {}
        if "latitude" not in geo or "longitude" not in geo:
            continue
        wlat, wlng = float(geo["latitude"]), float(geo["longitude"])
        loc = row.get("location") or {}
        cats = [c.get("name", "") for c in (row.get("categories") or []) if c.get("name")]
        glat, glng = convert_coordinates(wlat, wlng, "WGS84", "GCJ02")
        blat, blng = convert_coordinates(wlat, wlng, "WGS84", "BD09")
        items.append(
            {
                "name": row.get("name", ""),
                "fsq_id": row.get("fsq_id", ""),
                "address": loc.get("formatted_address", ""),
                "categories": cats,
                "coords": {
                    "wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)},
                    "gcj02": {"lat": round(glat, 6), "lng": round(glng, 6)},
                    "bd09": {"lat": round(blat, 6), "lng": round(blng, 6)},
                },
                "links": map_links(wlat, wlng, "WGS84"),
            }
        )

    return {"provider": "foursquare", "count": len(items), "items": items}
