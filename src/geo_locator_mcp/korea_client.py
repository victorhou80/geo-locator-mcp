"""South Korea map adapters: Kakao Local Keyword Search & Naver Cloud Geocoding."""

from __future__ import annotations

import os
from typing import Any

import httpx

from .coords import convert_coordinates, map_links

KAKAO_SEARCH_URL = "https://dapi.kakao.com/v2/local/search/keyword.json"
NAVER_GEOCODE_URL = "https://naveropenapi.apigw.ntruss.com/map-geocode/v2/geocode"


def get_kakao_key() -> str:
    return os.getenv("KAKAO_REST_API_KEY", "").strip()


def get_naver_creds() -> tuple[str, str]:
    return (
        os.getenv("NAVER_CLIENT_ID", "").strip(),
        os.getenv("NAVER_CLIENT_SECRET", "").strip(),
    )


async def kakao_search_poi(
    query: str,
    location: tuple[float, float] | None = None,
    input_crs: str = "WGS84",
    radius_m: int = 2000,
    limit: int = 15,
    key: str | None = None,
) -> dict[str, Any]:
    api_key = (key or get_kakao_key()).strip()
    if not api_key:
        raise RuntimeError(
            "KAKAO_REST_API_KEY is not set. Create a key at https://developers.kakao.com/ "
            "and set KAKAO_REST_API_KEY."
        )

    params: dict[str, Any] = {
        "query": query,
        "size": max(1, min(limit, 15)),
    }
    if location is not None:
        wlat, wlng = convert_coordinates(location[0], location[1], input_crs, "WGS84")
        params["y"] = f"{wlat:.6f}"
        params["x"] = f"{wlng:.6f}"
        params["radius"] = max(50, min(radius_m, 20000))

    headers = {"Authorization": f"KakaoAK {api_key}"}
    timeout = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
    async with httpx.AsyncClient(timeout=timeout, headers=headers, follow_redirects=True) as client:
        resp = await client.get(KAKAO_SEARCH_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    items: list[dict[str, Any]] = []
    for row in data.get("documents", []) or []:
        if "y" not in row or "x" not in row:
            continue
        wlat, wlng = float(row["y"]), float(row["x"])
        glat, glng = convert_coordinates(wlat, wlng, "WGS84", "GCJ02")
        blat, blng = convert_coordinates(wlat, wlng, "WGS84", "BD09")
        items.append(
            {
                "name": row.get("place_name", ""),
                "id": row.get("id", ""),
                "category": row.get("category_name", ""),
                "address": row.get("road_address_name") or row.get("address_name", ""),
                "coords": {
                    "wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)},
                    "gcj02": {"lat": round(glat, 6), "lng": round(glng, 6)},
                    "bd09": {"lat": round(blat, 6), "lng": round(blng, 6)},
                },
                "links": map_links(wlat, wlng, "WGS84"),
            }
        )

    return {"provider": "kakao", "count": len(items), "items": items}


async def naver_search_poi(
    query: str,
    location: tuple[float, float] | None = None,
    input_crs: str = "WGS84",
    limit: int = 10,
    client_id: str | None = None,
    client_secret: str | None = None,
) -> dict[str, Any]:
    cid, csec = get_naver_creds()
    cid = (client_id or cid).strip()
    csec = (client_secret or csec).strip()
    if not cid or not csec:
        raise RuntimeError(
            "NAVER_CLIENT_ID / NAVER_CLIENT_SECRET are not set. Enable Maps Geocoding on "
            "Naver Cloud Platform and set both env vars."
        )

    params: dict[str, Any] = {"query": query, "count": max(1, min(limit, 20))}
    if location is not None:
        wlat, wlng = convert_coordinates(location[0], location[1], input_crs, "WGS84")
        params["coordinate"] = f"{wlng:.6f},{wlat:.6f}"

    headers = {
        "x-ncp-apigw-api-key-id": cid,
        "x-ncp-apigw-api-key": csec,
    }
    timeout = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
    async with httpx.AsyncClient(timeout=timeout, headers=headers, follow_redirects=True) as client:
        resp = await client.get(NAVER_GEOCODE_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    items: list[dict[str, Any]] = []
    for row in data.get("addresses", []) or []:
        if "y" not in row or "x" not in row:
            continue
        wlat, wlng = float(row["y"]), float(row["x"])
        glat, glng = convert_coordinates(wlat, wlng, "WGS84", "GCJ02")
        blat, blng = convert_coordinates(wlat, wlng, "WGS84", "BD09")
        items.append(
            {
                "name": row.get("roadAddress") or row.get("jibunAddress", ""),
                "address": row.get("roadAddress") or row.get("jibunAddress", ""),
                "english_address": row.get("englishAddress", ""),
                "coords": {
                    "wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)},
                    "gcj02": {"lat": round(glat, 6), "lng": round(glng, 6)},
                    "bd09": {"lat": round(blat, 6), "lng": round(blng, 6)},
                },
                "links": map_links(wlat, wlng, "WGS84"),
            }
        )

    return {"provider": "naver", "count": len(items), "items": items}
