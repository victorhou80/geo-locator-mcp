"""geo-locator-mcp: Unified MCP Server for major Chinese & global map platforms."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from mcp.server.mcpserver import Image, MCPServer

from .baidu_client import fetch_baidu_panorama_views, get_output_dir
from .coords import convert_coordinates, haversine_m, map_links, normalize_crs
from .osm_client import (
    LANDMARK_FILTERS,
    OVERPASS_ENDPOINTS,
    find_intersections,
    find_nearby_landmarks,
    geocode_nominatim,
    search_osm_pois,
)
from .providers import (
    POI_PROVIDERS,
    STREETVIEW_PROVIDERS,
    provider_status,
    unified_fetch_streetview,
    unified_search_poi,
)

# Load .env from project root if present
_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
if _ENV_FILE.exists():
    load_dotenv(_ENV_FILE)

mcp = MCPServer(
    name="geo-locator-mcp",
    instructions=(
        "Unified map, road-network, and street-view MCP toolkit supporting 14 POI "
        "providers (OSM free, Baidu, Amap, Tencent, Tianditu, Google, Mapbox, HERE, "
        "TomTom, Azure Maps, Foursquare, Yandex, Kakao, Naver), 4 street-view sources "
        "(Baidu Panorama v2, Google Street View Static, Mapillary, KartaView free), "
        "and 15 platform deep-links (including Apple Maps & Bing Maps). "
        "Never fabricate an exact address without evidence."
    ),
)


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


@mcp.tool()
def check_capabilities() -> str:
    """Check readiness of all POI providers, street-view providers, CRS, and deep-link platforms."""
    return _json(
        {
            "version": "0.3.2",
            "coordinate_systems": ["WGS84 (CGCS2000)", "GCJ02", "BD09"],
            "osm_free": {
                "enabled": True,
                "overpass_endpoints": OVERPASS_ENDPOINTS,
                "landmark_categories": sorted(LANDMARK_FILTERS.keys()),
            },
            **provider_status(),
            "output_dir": str(get_output_dir()),
        }
    )


@mcp.tool()
def convert_coords(
    lat: float,
    lng: float,
    from_crs: str = "WGS84",
    to_crs: str = "BD09",
) -> str:
    """Convert coordinates across WGS84/CGCS2000, GCJ02, and BD09 + generate 11 platform deep-links."""
    src = normalize_crs(from_crs)
    dst = normalize_crs(to_crs)
    tlat, tlng = convert_coordinates(lat, lng, src, dst)
    wlat, wlng = convert_coordinates(lat, lng, src, "WGS84")
    glat, glng = convert_coordinates(lat, lng, src, "GCJ02")
    blat, blng = convert_coordinates(lat, lng, src, "BD09")
    return _json(
        {
            "input": {"crs": src, "lat": lat, "lng": lng},
            "output": {"crs": dst, "lat": round(tlat, 6), "lng": round(tlng, 6)},
            "all": {
                "wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)},
                "gcj02": {"lat": round(glat, 6), "lng": round(glng, 6)},
                "bd09": {"lat": round(blat, 6), "lng": round(blng, 6)},
            },
            "links": map_links(lat, lng, src),
        }
    )


@mcp.tool()
def measure_distance_m(
    lat1: float,
    lng1: float,
    lat2: float,
    lng2: float,
    crs1: str = "WGS84",
    crs2: str = "WGS84",
) -> str:
    """Calculate great-circle distance in meters between two coordinates (mixed CRS supported)."""
    w1_lat, w1_lng = convert_coordinates(lat1, lng1, crs1, "WGS84")
    w2_lat, w2_lng = convert_coordinates(lat2, lng2, crs2, "WGS84")
    return _json({"distance_m": round(haversine_m(w1_lat, w1_lng, w2_lat, w2_lng), 2)})


@mcp.tool()
async def osm_geocode(
    query: str,
    limit: int = 5,
    country_codes: str = "",
) -> str:
    """Free OpenStreetMap Nominatim geocoding (worldwide, no API key required)."""
    cc = country_codes.strip().lower() or None
    results = await geocode_nominatim(query, limit=limit, country_codes=cc)
    return _json({"query": query, "count": len(results), "results": results})


@mcp.tool()
async def osm_search_pois(
    area_name: str,
    keyword: str = "",
    category: str = "",
    limit: int = 25,
) -> str:
    """Free Overpass API search for POIs inside a city/district (worldwide, no API key required)."""
    res = await search_osm_pois(
        area_name=area_name,
        keyword=keyword.strip() or None,
        category=category.strip() or None,
        limit=limit,
    )
    return _json(res)


@mcp.tool()
async def osm_find_intersections(
    lat: float,
    lng: float,
    input_crs: str = "WGS84",
    radius_m: int = 200,
    min_degree: int = 3,
    limit: int = 25,
) -> str:
    """Find T-junctions and crossroads around a coordinate using free OSM road topology."""
    res = await find_intersections(
        lat=lat,
        lng=lng,
        input_crs=input_crs,
        radius_m=radius_m,
        min_degree=min_degree,
        limit=limit,
    )
    return _json(res)


@mcp.tool()
async def osm_find_nearby_landmarks(
    lat: float,
    lng: float,
    input_crs: str = "WGS84",
    radius_m: int = 250,
    categories: list[str] | None = None,
    limit: int = 30,
) -> str:
    """Find nearby schools, hospitals, temples, government offices, or parks around a coordinate."""
    res = await find_nearby_landmarks(
        lat=lat,
        lng=lng,
        input_crs=input_crs,
        radius_m=radius_m,
        categories=categories,
        limit=limit,
    )
    return _json(res)


@mcp.tool()
async def search_poi(
    query: str,
    region: str = "",
    provider: str = "auto",
    lat: float | None = None,
    lng: float | None = None,
    input_crs: str = "WGS84",
    radius_m: int = 1000,
    limit: int = 15,
) -> str:
    """Unified POI search across 14 Chinese, East Asian, CIS, and global map providers.

    Supported providers: auto, osm (free), baidu, amap, tencent, tianditu, google,
    mapbox, here, tomtom, azure, foursquare, yandex, kakao, naver.
    """
    res = await unified_search_poi(
        query=query,
        region=region,
        provider=provider,
        lat=lat,
        lng=lng,
        input_crs=input_crs,
        radius_m=radius_m,
        limit=limit,
    )
    return _json(res)


@mcp.tool()
async def search_china_poi(
    query: str,
    region: str = "北京市",
    provider: str = "auto",
    lat: float | None = None,
    lng: float | None = None,
    input_crs: str = "WGS84",
    radius_m: int = 1000,
    limit: int = 15,
) -> str:
    """Backward-compatible alias for search_poi focused on Chinese map providers."""
    res = await unified_search_poi(
        query=query,
        region=region,
        provider=provider,
        lat=lat,
        lng=lng,
        input_crs=input_crs,
        radius_m=radius_m,
        limit=limit,
    )
    return _json(res)


@mcp.tool()
async def fetch_streetview(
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
    return_inline_image: bool = True,
) -> Any:
    """Unified street-view imagery fetcher across Baidu, Google, Mapillary, and KartaView (free).

    Supported providers: auto, baidu, google, mapillary, kartaview (no API key required).
    Saves individual shots + labeled contact-sheet grid into outputs/.
    """
    try:
        res = await unified_fetch_streetview(
            lat=lat,
            lng=lng,
            input_crs=input_crs,
            provider=provider,
            headings=headings,
            pitch=pitch,
            fov=fov,
            width=width,
            height=height,
            label=label,
        )
    except Exception as exc:
        return _json({"error": str(exc), "provider": provider})
    summary = _json(res)
    if return_inline_image and res.get("contact_sheet"):
        return [summary, Image(path=res["contact_sheet"])]
    return summary


@mcp.tool()
async def fetch_baidu_panorama(
    lat: float,
    lng: float,
    input_crs: str = "WGS84",
    headings: list[int] | None = None,
    pitch: int = 0,
    fov: int = 90,
    width: int = 640,
    height: int = 400,
    label: str = "candidate",
    return_inline_image: bool = True,
) -> Any:
    """Backward-compatible tool specifically calling Baidu Panorama v2 static street-view."""
    try:
        res = await fetch_baidu_panorama_views(
            lat=lat,
            lng=lng,
            input_crs=input_crs,
            headings=headings,
            pitch=pitch,
            fov=fov,
            width=width,
            height=height,
            label=label,
        )
    except Exception as exc:
        return _json({"error": str(exc), "provider": "baidu"})
    summary = _json(res)
    if return_inline_image and res.get("contact_sheet"):
        return [summary, Image(path=res["contact_sheet"])]
    return summary


def main() -> None:
    transport = os.getenv("MCP_TRANSPORT", "stdio").strip().lower()
    if transport not in {"stdio", "sse", "streamable-http"}:
        transport = "stdio"
    mcp.run(transport=transport)  # type: ignore[arg-type]


if __name__ == "__main__":
    main()
