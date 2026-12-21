"""Yandex Geocoder HTTP API client (Russia / CIS / Global, WGS-84)."""

from __future__ import annotations

import os
from typing import Any

import httpx

from .coords import convert_coordinates, map_links

YANDEX_GEOCODE_URL = "https://geocode-maps.yandex.ru/1.x/"


def get_yandex_key() -> str:
    return os.getenv("YANDEX_MAPS_API_KEY", "").strip()


async def yandex_search_poi(
    query: str,
    location: tuple[float, float] | None = None,
    input_crs: str = "WGS84",
    limit: int = 10,
    key: str | None = None,
) -> dict[str, Any]:
    api_key = (key or get_yandex_key()).strip()
    if not api_key:
        raise RuntimeError(
            "YANDEX_MAPS_API_KEY is not set. Create a key at https://developer.tech.yandex.com/ "
            "and set YANDEX_MAPS_API_KEY."
        )

    params: dict[str, Any] = {
        "apikey": api_key,
        "geocode": query,
        "format": "json",
        "results": max(1, min(limit, 20)),
        "lang": "en_US",
    }
    if location is not None:
        wlat, wlng = convert_coordinates(location[0], location[1], input_crs, "WGS84")
        params["ll"] = f"{wlng:.6f},{wlat:.6f}"

    timeout = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        resp = await client.get(YANDEX_GEOCODE_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    members = (
        (data.get("response") or {})
        .get("GeoObjectCollection", {})
        .get("featureMember", [])
    )
    items: list[dict[str, Any]] = []
    for entry in members:
        obj = entry.get("GeoObject") or {}
        pos = ((obj.get("Point") or {}).get("pos") or "").strip()
        if " " not in pos:
            continue
        wlng_s, wlat_s = pos.split(" ", 1)
        wlat, wlng = float(wlat_s), float(wlng_s)
        glat, glng = convert_coordinates(wlat, wlng, "WGS84", "GCJ02")
        blat, blng = convert_coordinates(wlat, wlng, "WGS84", "BD09")
        items.append(
            {
                "name": obj.get("name", ""),
                "address": obj.get("description", ""),
                "coords": {
                    "wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)},
                    "gcj02": {"lat": round(glat, 6), "lng": round(glng, 6)},
                    "bd09": {"lat": round(blat, 6), "lng": round(blng, 6)},
                },
                "links": map_links(wlat, wlng, "WGS84"),
            }
        )

    return {"provider": "yandex", "count": len(items), "items": items}
