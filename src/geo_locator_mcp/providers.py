"""Unified Map & Street-View Provider Registry (v0.3.0).

Covers 14 POI/geocoding providers, 4 street-view imagery providers (2 free),
and 15 platform deep-links across China, East Asia, Russia/CIS, and global maps.
"""

from __future__ import annotations

from typing import Any

from .amap_client import amap_search_poi, get_amap_key
from .azure_client import azure_search_poi, get_azure_key
from .baidu_client import baidu_search_poi, fetch_baidu_panorama_views, get_baidu_ak
from .coords import convert_coordinates, out_of_china
from .foursquare_client import foursquare_search_poi, get_foursquare_key
from .google_client import fetch_google_streetview_views, get_google_key, google_search_poi
from .here_client import get_here_key, here_search_poi
from .kartaview_client import fetch_kartaview_views
from .korea_client import get_kakao_key, get_naver_creds, kakao_search_poi, naver_search_poi
from .mapbox_client import get_mapbox_token, mapbox_search_poi
from .mapillary_client import fetch_mapillary_views, get_mapillary_token
from .osm_client import geocode_nominatim, search_osm_pois
from .tencent_client import get_tencent_key, tencent_search_poi
from .tianditu_client import get_tianditu_key, tianditu_search_poi
from .tomtom_client import get_tomtom_key, tomtom_search_poi
from .yandex_client import get_yandex_key, yandex_search_poi

POI_PROVIDERS = (
    "osm",
    "baidu",
    "amap",
    "tencent",
    "tianditu",
    "google",
    "mapbox",
    "here",
    "tomtom",
    "azure",
    "foursquare",
    "yandex",
    "kakao",
    "naver",
)
STREETVIEW_PROVIDERS = ("baidu", "google", "mapillary", "kartaview")


def _naver_configured() -> bool:
    cid, csec = get_naver_creds()
    return bool(cid and csec)


def provider_status() -> dict[str, Any]:
    """Return boolean readiness flags for every supported map/street-view provider."""
    return {
        "poi_providers": {
            "osm": {"configured": True, "region": "global", "crs": "WGS84", "key_env": None},
            "baidu": {"configured": bool(get_baidu_ak()), "region": "cn", "crs": "BD09", "key_env": "BAIDU_MAPS_AK"},
            "amap": {"configured": bool(get_amap_key()), "region": "cn", "crs": "GCJ02", "key_env": "AMAP_KEY"},
            "tencent": {"configured": bool(get_tencent_key()), "region": "cn", "crs": "GCJ02", "key_env": "TENCENT_MAP_KEY"},
            "tianditu": {"configured": bool(get_tianditu_key()), "region": "cn", "crs": "CGCS2000/WGS84", "key_env": "TIANDITU_KEY"},
            "google": {"configured": bool(get_google_key()), "region": "global", "crs": "WGS84", "key_env": "GOOGLE_MAPS_API_KEY"},
            "mapbox": {"configured": bool(get_mapbox_token()), "region": "global", "crs": "WGS84", "key_env": "MAPBOX_TOKEN"},
            "here": {"configured": bool(get_here_key()), "region": "global", "crs": "WGS84", "key_env": "HERE_API_KEY"},
            "tomtom": {"configured": bool(get_tomtom_key()), "region": "global", "crs": "WGS84", "key_env": "TOMTOM_API_KEY"},
            "azure": {"configured": bool(get_azure_key()), "region": "global", "crs": "WGS84", "key_env": "AZURE_MAPS_KEY"},
            "foursquare": {"configured": bool(get_foursquare_key()), "region": "global", "crs": "WGS84", "key_env": "FOURSQUARE_API_KEY"},
            "yandex": {"configured": bool(get_yandex_key()), "region": "ru/cis/global", "crs": "WGS84", "key_env": "YANDEX_MAPS_API_KEY"},
            "kakao": {"configured": bool(get_kakao_key()), "region": "kr", "crs": "WGS84", "key_env": "KAKAO_REST_API_KEY"},
            "naver": {"configured": _naver_configured(), "region": "kr", "crs": "WGS84", "key_env": "NAVER_CLIENT_ID+NAVER_CLIENT_SECRET"},
        },
        "streetview_providers": {
            "baidu": {"configured": bool(get_baidu_ak()), "region": "cn", "crs": "BD09", "key_env": "BAIDU_MAPS_AK"},
            "google": {"configured": bool(get_google_key()), "region": "global", "crs": "WGS84", "key_env": "GOOGLE_MAPS_API_KEY"},
            "mapillary": {"configured": bool(get_mapillary_token()), "region": "global", "crs": "WGS84", "key_env": "MAPILLARY_TOKEN"},
            "kartaview": {"configured": True, "region": "global", "crs": "WGS84", "key_env": None},
        },
        "deep_link_platforms": [
            "openstreetmap",
            "amap",
            "baidu_map",
            "tencent_map",
            "tianditu",
            "google_maps",
            "google_streetview",
            "apple_maps",
            "bing_maps",
            "here_wego",
            "yandex_maps",
            "kakao_map",
            "naver_map",
            "mapillary",
            "kartaview",
        ],
    }


def _detect_region(region: str, location: tuple[float, float] | None, input_crs: str) -> str:
    low = region.strip().lower()
    if any("\uac00" <= ch <= "\ud7a3" for ch in region) or any(
        tok in low for tok in ("korea", "seoul", "busan", "incheon")
    ):
        return "kr"
    if any("\u0400" <= ch <= "\u04ff" for ch in region) or any(
        tok in low for tok in ("russia", "moscow", "st. petersburg", "belarus", "kazakhstan")
    ):
        return "ru"
    if location is not None:
        wlat, wlng = convert_coordinates(location[0], location[1], input_crs, "WGS84")
        if 33.0 <= wlat <= 38.7 and 124.5 <= wlng <= 131.0:
            return "kr"
        if not out_of_china(wlat, wlng):
            return "cn"
        return "global"
    if any("\u4e00" <= ch <= "\u9fff" for ch in region) or any(
        tok in low for tok in ("china", "beijing", "shanghai", "guangzhou", "shenzhen", "chengdu", "hangzhou")
    ):
        return "cn"
    return "global"


def select_poi_provider(
    requested: str,
    region: str = "",
    location: tuple[float, float] | None = None,
    input_crs: str = "WGS84",
) -> str:
    """Resolve 'auto' to the best configured POI provider for the detected region."""
    pref = requested.strip().lower()
    if pref != "auto":
        if pref not in POI_PROVIDERS:
            raise ValueError(f"Unsupported provider '{requested}'. Valid: auto, {', '.join(POI_PROVIDERS)}")
        return pref

    reg = _detect_region(region, location, input_crs)
    order: list[tuple[str, bool]]
    if reg == "cn":
        order = [
            ("baidu", bool(get_baidu_ak())),
            ("amap", bool(get_amap_key())),
            ("tencent", bool(get_tencent_key())),
            ("tianditu", bool(get_tianditu_key())),
            ("google", bool(get_google_key())),
            ("here", bool(get_here_key())),
            ("tomtom", bool(get_tomtom_key())),
            ("azure", bool(get_azure_key())),
        ]
    elif reg == "kr":
        order = [
            ("kakao", bool(get_kakao_key())),
            ("naver", _naver_configured()),
            ("google", bool(get_google_key())),
            ("here", bool(get_here_key())),
            ("mapbox", bool(get_mapbox_token())),
        ]
    elif reg == "ru":
        order = [
            ("yandex", bool(get_yandex_key())),
            ("here", bool(get_here_key())),
            ("google", bool(get_google_key())),
            ("mapbox", bool(get_mapbox_token())),
            ("tomtom", bool(get_tomtom_key())),
        ]
    else:
        order = [
            ("google", bool(get_google_key())),
            ("mapbox", bool(get_mapbox_token())),
            ("here", bool(get_here_key())),
            ("tomtom", bool(get_tomtom_key())),
            ("azure", bool(get_azure_key())),
            ("foursquare", bool(get_foursquare_key())),
            ("yandex", bool(get_yandex_key())),
        ]

    for name, ok in order:
        if ok:
            return name
    return "osm"


def select_streetview_provider(
    requested: str,
    lat: float,
    lng: float,
    input_crs: str = "WGS84",
) -> str:
    """Resolve 'auto' to the best configured street-view provider for coordinates."""
    pref = requested.strip().lower()
    if pref != "auto":
        if pref not in STREETVIEW_PROVIDERS:
            raise ValueError(
                f"Unsupported street-view provider '{requested}'. Valid: auto, {', '.join(STREETVIEW_PROVIDERS)}"
            )
        return pref

    wlat, wlng = convert_coordinates(lat, lng, input_crs, "WGS84")
    in_cn = not out_of_china(wlat, wlng)
    if in_cn:
        if get_baidu_ak():
            return "baidu"
        if get_mapillary_token():
            return "mapillary"
        if get_google_key():
            return "google"
        return "kartaview"
    if get_google_key():
        return "google"
    if get_mapillary_token():
        return "mapillary"
    return "kartaview"


async def unified_search_poi(
    query: str,
    region: str = "",
    provider: str = "auto",
    lat: float | None = None,
    lng: float | None = None,
    input_crs: str = "WGS84",
    radius_m: int = 1000,
    limit: int = 15,
) -> dict[str, Any]:
    loc = (lat, lng) if (lat is not None and lng is not None) else None
    chosen = select_poi_provider(provider, region=region, location=loc, input_crs=input_crs)
    full_q = f"{region} {query}".strip() if (region and chosen in {"mapbox", "here", "tomtom", "azure", "yandex", "naver"}) else query

    if chosen == "baidu":
        return await baidu_search_poi(query=query, region=region or "北京市", location=loc, input_crs=input_crs, radius_m=radius_m, page_size=limit)
    if chosen == "amap":
        return await amap_search_poi(keywords=query, city=region or "北京", location=loc, input_crs=input_crs, radius_m=radius_m, offset=limit)
    if chosen == "tencent":
        return await tencent_search_poi(keyword=query, region=region or "北京市", location=loc, input_crs=input_crs, radius_m=radius_m, page_size=limit)
    if chosen == "tianditu":
        return await tianditu_search_poi(keyword=query, location=loc, input_crs=input_crs, radius_m=radius_m, count=limit)
    if chosen == "google":
        return await google_search_poi(query=query, region=region, location=loc, input_crs=input_crs, radius_m=radius_m, limit=limit)
    if chosen == "mapbox":
        return await mapbox_search_poi(query=full_q, location=loc, input_crs=input_crs, limit=limit)
    if chosen == "here":
        return await here_search_poi(query=full_q, location=loc, input_crs=input_crs, limit=limit)
    if chosen == "tomtom":
        return await tomtom_search_poi(query=full_q, location=loc, input_crs=input_crs, radius_m=radius_m, limit=limit)
    if chosen == "azure":
        return await azure_search_poi(query=full_q, location=loc, input_crs=input_crs, radius_m=radius_m, limit=limit)
    if chosen == "foursquare":
        return await foursquare_search_poi(query=query, location=loc, input_crs=input_crs, radius_m=radius_m, limit=limit)
    if chosen == "yandex":
        return await yandex_search_poi(query=full_q, location=loc, input_crs=input_crs, limit=limit)
    if chosen == "kakao":
        return await kakao_search_poi(query=query, location=loc, input_crs=input_crs, radius_m=radius_m, limit=limit)
    if chosen == "naver":
        return await naver_search_poi(query=full_q, location=loc, input_crs=input_crs, limit=limit)

    if region.strip():
        res = await search_osm_pois(area_name=region, keyword=query, limit=limit)
        res["provider"] = "osm"
        return res
    results = await geocode_nominatim(query, limit=limit, country_codes=None)
    return {"provider": "osm", "count": len(results), "items": results}


async def unified_fetch_streetview(
    lat: float,
    lng: float,
    input_crs: str = "WGS84",
    provider: str = "auto",
    headings: list[int] | None = None,
    pitch: int = 0,
    fov: int = 90,
    width: int = 640,
    height: int = 400,
    label: str = "candidate",
) -> dict[str, Any]:
    chosen = select_streetview_provider(provider, lat=lat, lng=lng, input_crs=input_crs)
    if chosen == "baidu":
        res = await fetch_baidu_panorama_views(
            lat=lat, lng=lng, input_crs=input_crs, headings=headings,
            pitch=pitch, fov=fov, width=width, height=height, label=label,
        )
        res["provider"] = "baidu_panorama"
        return res
    if chosen == "google":
        return await fetch_google_streetview_views(
            lat=lat, lng=lng, input_crs=input_crs, headings=headings,
            pitch=pitch, fov=fov, width=width, height=height, label=label,
        )
    if chosen == "mapillary":
        return await fetch_mapillary_views(lat=lat, lng=lng, input_crs=input_crs, label=label)
    return await fetch_kartaview_views(lat=lat, lng=lng, input_crs=input_crs, label=label)
