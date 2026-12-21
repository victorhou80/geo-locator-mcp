"""Tencent Maps (QQ Map / 腾讯位置服务) WebService POI search client."""

from __future__ import annotations

import os
from typing import Any

import httpx

from .coords import convert_coordinates, map_links

TENCENT_SEARCH_URL = "https://apis.map.qq.com/ws/place/v1/search"


def get_tencent_key() -> str:
    return os.getenv("TENCENT_MAP_KEY", "").strip()


async def tencent_search_poi(
    keyword: str,
    region: str = "北京市",
    location: tuple[float, float] | None = None,
    input_crs: str = "WGS84",
    radius_m: int = 1000,
    page_size: int = 15,
    key: str | None = None,
) -> dict[str, Any]:
    api_key = (key or get_tencent_key()).strip()
    if not api_key:
        raise RuntimeError(
            "TENCENT_MAP_KEY is not set. Apply at https://lbs.qq.com/dev/console/key/manage "
            "and set TENCENT_MAP_KEY in .env or MCP env."
        )

    if location is not None:
        glat, glng = convert_coordinates(location[0], location[1], input_crs, "GCJ02")
        boundary = f"nearby({glat:.6f},{glng:.6f},{max(50, min(radius_m, 10000))})"
    else:
        boundary = f"region({region},0)"

    params: dict[str, Any] = {
        "keyword": keyword,
        "boundary": boundary,
        "page_size": max(1, min(page_size, 20)),
        "key": api_key,
    }
    timeout = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        resp = await client.get(TENCENT_SEARCH_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    if data.get("status") != 0:
        raise RuntimeError(
            f"Tencent Map API error (status={data.get('status')}): {data.get('message')}"
        )

    items: list[dict[str, Any]] = []
    for row in data.get("data", []):
        loc = row.get("location") or {}
        if "lat" not in loc or "lng" not in loc:
            continue
        glat, glng = float(loc["lat"]), float(loc["lng"])
        wlat, wlng = convert_coordinates(glat, glng, "GCJ02", "WGS84")
        blat, blng = convert_coordinates(glat, glng, "GCJ02", "BD09")
        items.append(
            {
                "name": row.get("title", ""),
                "id": row.get("id", ""),
                "category": row.get("category", ""),
                "address": row.get("address", ""),
                "coords": {
                    "gcj02": {"lat": round(glat, 6), "lng": round(glng, 6)},
                    "wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)},
                    "bd09": {"lat": round(blat, 6), "lng": round(blng, 6)},
                },
                "links": map_links(glat, glng, "GCJ02"),
            }
        )

    return {"provider": "tencent", "count": len(items), "items": items}
