"""Pure-math coordinate conversions between WGS-84, GCJ-02, and BD-09."""

from __future__ import annotations

import math
from typing import Literal

CRS = Literal["WGS84", "GCJ02", "BD09"]

_PI = math.pi
_X_PI = _PI * 3000.0 / 180.0
_A = 6378245.0  # Semi-major axis of Krasovsky 1940 ellipsoid
_EE = 0.00669342162296594323  # Eccentricity squared
_EARTH_RADIUS_M = 6371000.0


def normalize_crs(crs: str) -> CRS:
    """Normalize common CRS aliases to WGS84, GCJ02, or BD09."""
    key = crs.strip().upper().replace("-", "").replace("_", "").replace(" ", "")
    if key in {
        "WGS84", "GPS", "EPSG4326", "OSM", "CGCS2000", "TIANDITU",
        "GOOGLEGLOBAL", "MAPBOX", "MAPILLARY", "KARTAVIEW", "BING",
        "AZURE", "HERE", "TOMTOM", "FOURSQUARE", "YANDEX", "APPLE",
        "KAKAO", "NAVER",
    }:
        return "WGS84"
    if key in {"GCJ02", "AMAP", "GAODE", "TENCENT", "QQ", "MARS", "GOOGLECN"}:
        return "GCJ02"
    if key in {"BD09", "BD09LL", "BAIDU"}:
        return "BD09"
    raise ValueError(
        f"Unsupported CRS '{crs}'. Use one of: WGS84 (CGCS2000), GCJ02, BD09."
    )


def out_of_china(lat: float, lng: float) -> bool:
    """Return True if coordinate lies outside the rough China bounding box."""
    return not (72.004 <= lng <= 137.8347 and 0.8293 <= lat <= 55.8271)


def _transform_lat(x: float, y: float) -> float:
    ret = (
        -100.0
        + 2.0 * x
        + 3.0 * y
        + 0.2 * y * y
        + 0.1 * x * y
        + 0.2 * math.sqrt(abs(x))
    )
    ret += (20.0 * math.sin(6.0 * x * _PI) + 20.0 * math.sin(2.0 * x * _PI)) * 2.0 / 3.0
    ret += (20.0 * math.sin(y * _PI) + 40.0 * math.sin(y / 3.0 * _PI)) * 2.0 / 3.0
    ret += (160.0 * math.sin(y / 12.0 * _PI) + 320.0 * math.sin(y * _PI / 30.0)) * 2.0 / 3.0
    return ret


def _transform_lng(x: float, y: float) -> float:
    ret = (
        300.0
        + x
        + 2.0 * y
        + 0.1 * x * x
        + 0.1 * x * y
        + 0.1 * math.sqrt(abs(x))
    )
    ret += (20.0 * math.sin(6.0 * x * _PI) + 20.0 * math.sin(2.0 * x * _PI)) * 2.0 / 3.0
    ret += (20.0 * math.sin(x * _PI) + 40.0 * math.sin(x / 3.0 * _PI)) * 2.0 / 3.0
    ret += (150.0 * math.sin(x / 12.0 * _PI) + 300.0 * math.sin(x / 30.0 * _PI)) * 2.0 / 3.0
    return ret


def wgs84_to_gcj02(lat: float, lng: float) -> tuple[float, float]:
    if out_of_china(lat, lng):
        return lat, lng
    dlat = _transform_lat(lng - 105.0, lat - 35.0)
    dlng = _transform_lng(lng - 105.0, lat - 35.0)
    radlat = lat / 180.0 * _PI
    magic = math.sin(radlat)
    magic = 1.0 - _EE * magic * magic
    sqrtmagic = math.sqrt(magic)
    dlat = (dlat * 180.0) / ((_A * (1.0 - _EE)) / (magic * sqrtmagic) * _PI)
    dlng = (dlng * 180.0) / (_A / sqrtmagic * math.cos(radlat) * _PI)
    return lat + dlat, lng + dlng


def gcj02_to_wgs84(lat: float, lng: float) -> tuple[float, float]:
    """Invert GCJ-02 to WGS-84 via fixed-point iteration (sub-millimeter accuracy)."""
    if out_of_china(lat, lng):
        return lat, lng
    wlat, wlng = lat, lng
    for _ in range(5):
        glat, glng = wgs84_to_gcj02(wlat, wlng)
        wlat += lat - glat
        wlng += lng - glng
    return wlat, wlng


def gcj02_to_bd09(lat: float, lng: float) -> tuple[float, float]:
    if out_of_china(lat, lng):
        return lat, lng
    z = math.sqrt(lng * lng + lat * lat) + 0.00002 * math.sin(lat * _X_PI)
    theta = math.atan2(lat, lng) + 0.000003 * math.cos(lng * _X_PI)
    return z * math.sin(theta) + 0.006, z * math.cos(theta) + 0.0065


def bd09_to_gcj02(lat: float, lng: float) -> tuple[float, float]:
    if out_of_china(lat, lng):
        return lat, lng
    x = lng - 0.0065
    y = lat - 0.006
    z = math.sqrt(x * x + y * y) - 0.00002 * math.sin(y * _X_PI)
    theta = math.atan2(y, x) - 0.000003 * math.cos(x * _X_PI)
    return z * math.sin(theta), z * math.cos(theta)


def convert_coordinates(
    lat: float, lng: float, from_crs: str, to_crs: str
) -> tuple[float, float]:
    src = normalize_crs(from_crs)
    dst = normalize_crs(to_crs)
    if src == dst:
        return lat, lng

    # Convert to WGS84 pivot first
    if src == "WGS84":
        wlat, wlng = lat, lng
    elif src == "GCJ02":
        wlat, wlng = gcj02_to_wgs84(lat, lng)
    else:  # BD09
        glat, glng = bd09_to_gcj02(lat, lng)
        wlat, wlng = gcj02_to_wgs84(glat, glng)

    # Convert WGS84 pivot to target
    if dst == "WGS84":
        return wlat, wlng
    glat, glng = wgs84_to_gcj02(wlat, wlng)
    if dst == "GCJ02":
        return glat, glng
    return gcj02_to_bd09(glat, glng)


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two WGS-84 coordinates in meters."""
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * _EARTH_RADIUS_M * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def bearing_deg(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Initial compass bearing in degrees [0, 360) from point 1 to point 2."""
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dl = math.radians(lng2 - lng1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def compass_label(deg: float) -> str:
    dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    idx = int(((deg % 360.0) + 22.5) // 45.0) % 8
    return dirs[idx]


def map_links(lat: float, lng: float, input_crs: str = "WGS84") -> dict[str, str]:
    """Generate clickable deep-links for 15 major global and regional map platforms."""
    wlat, wlng = convert_coordinates(lat, lng, input_crs, "WGS84")
    glat, glng = convert_coordinates(lat, lng, input_crs, "GCJ02")
    blat, blng = convert_coordinates(lat, lng, input_crs, "BD09")
    return {
        "openstreetmap": f"https://www.openstreetmap.org/?mlat={wlat:.6f}&mlon={wlng:.6f}#map=18/{wlat:.6f}/{wlng:.6f}",
        "amap": f"https://uri.amap.com/marker?position={glng:.6f},{glat:.6f}&name=Candidate",
        "baidu_map": f"https://api.map.baidu.com/marker?location={blat:.6f},{blng:.6f}&title=Candidate&output=html",
        "tencent_map": f"https://apis.map.qq.com/uri/v1/marker?marker=coord:{glat:.6f},{glng:.6f};title:Candidate&referer=geo-locator-mcp",
        "tianditu": f"https://map.tianditu.gov.cn/?lon={wlng:.6f}&lat={wlat:.6f}&zoom=17",
        "google_maps": f"https://www.google.com/maps/search/?api=1&query={wlat:.6f},{wlng:.6f}",
        "google_streetview": f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={wlat:.6f},{wlng:.6f}",
        "apple_maps": f"https://maps.apple.com/?ll={wlat:.6f},{wlng:.6f}&z=17&q=Candidate",
        "bing_maps": f"https://www.bing.com/maps?cp={wlat:.6f}~{wlng:.6f}&lvl=17&sp=point.{wlat:.6f}_{wlng:.6f}_Candidate",
        "here_wego": f"https://wego.here.com/?map={wlat:.6f},{wlng:.6f},17,normal",
        "yandex_maps": f"https://yandex.com/maps/?pt={wlng:.6f},{wlat:.6f}&z=17&l=map",
        "kakao_map": f"https://map.kakao.com/link/map/Candidate,{wlat:.6f},{wlng:.6f}",
        "naver_map": f"https://map.naver.com/p?c={wlng:.6f},{wlat:.6f},17,0,0,0,dh",
        "mapillary": f"https://www.mapillary.com/app/?lat={wlat:.6f}&lng={wlng:.6f}&z=17",
        "kartaview": f"https://kartaview.org/map/@{wlat:.6f},{wlng:.6f},17z",
    }
