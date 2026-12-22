"""Unit tests for geo-locator-mcp."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest
from PIL import Image

from geo_locator_mcp import server
from geo_locator_mcp.baidu_client import _parse_panorama_response, build_contact_sheet
from geo_locator_mcp.coords import (
    bearing_deg,
    compass_label,
    convert_coordinates,
    haversine_m,
    normalize_crs,
)
from geo_locator_mcp.osm_client import (
    build_poi_overpass_query,
    parse_intersections_from_overpass,
)


def test_normalize_crs_aliases():
    assert normalize_crs("wgs-84") == "WGS84"
    assert normalize_crs("GPS") == "WGS84"
    assert normalize_crs("amap") == "GCJ02"
    assert normalize_crs("bd09ll") == "BD09"
    with pytest.raises(ValueError):
        normalize_crs("UNKNOWN_CRS")


def test_coord_roundtrip_beijing_dongcheng():
    # Near Forbidden City / Dongcheng District
    wlat, wlng = 39.9289, 116.4164
    glat, glng = convert_coordinates(wlat, wlng, "WGS84", "GCJ02")
    blat, blng = convert_coordinates(wlat, wlng, "WGS84", "BD09")

    # GCJ02 and BD09 should differ significantly from WGS84 inside China
    assert haversine_m(wlat, wlng, glat, glng) > 200
    assert haversine_m(glat, glng, blat, blng) > 200

    # Round-trip back to WGS84 must be sub-meter accurate
    r1_lat, r1_lng = convert_coordinates(glat, glng, "GCJ02", "WGS84")
    r2_lat, r2_lng = convert_coordinates(blat, blng, "BD09", "WGS84")
    assert haversine_m(wlat, wlng, r1_lat, r1_lng) < 0.5
    assert haversine_m(wlat, wlng, r2_lat, r2_lng) < 1.0


def test_coord_outside_china_unchanged():
    lat, lng = 48.8566, 2.3522  # Paris
    assert convert_coordinates(lat, lng, "WGS84", "GCJ02") == (lat, lng)
    assert convert_coordinates(lat, lng, "WGS84", "BD09") == (lat, lng)


def test_bearing_and_compass():
    assert compass_label(bearing_deg(39.9, 116.4, 39.91, 116.4)) == "N"
    assert compass_label(bearing_deg(39.9, 116.4, 39.9, 116.41)) == "E"
    assert compass_label(bearing_deg(39.9, 116.4, 39.89, 116.4)) == "S"
    assert compass_label(bearing_deg(39.9, 116.4, 39.9, 116.39)) == "W"


def test_build_poi_overpass_query():
    ql = build_poi_overpass_query((39.9, 116.4, 39.95, 116.45), category="market", limit=10)
    assert "marketplace" in ql
    assert "out center 10;" in ql

    ql_kw = build_poi_overpass_query((39.9, 116.4, 39.95, 116.45), keyword='菜"市场')
    assert '\\"' in ql_kw


def test_parse_intersections_t_and_cross():
    elements = [
        {"type": "node", "id": 1, "lat": 39.9200, "lon": 116.4100},  # T-junction
        {"type": "node", "id": 2, "lat": 39.9200, "lon": 116.4110},  # East
        {"type": "node", "id": 3, "lat": 39.9200, "lon": 116.4090},  # West
        {"type": "node", "id": 4, "lat": 39.9210, "lon": 116.4100},  # North
        {"type": "node", "id": 5, "lat": 39.9190, "lon": 116.4100},  # South (node 1 becomes Cross if linked)
        {"type": "way", "id": 10, "nodes": [3, 1, 2], "tags": {"highway": "residential", "name": "东横巷"}},
        {"type": "way", "id": 11, "nodes": [4, 1], "tags": {"highway": "service", "name": "北窄胡同"}},
    ]
    t_res = parse_intersections_from_overpass(elements, 39.9200, 116.4100, min_degree=3)
    assert len(t_res) == 1
    assert t_res[0]["type"] == "T-junction"
    assert t_res[0]["degree"] == 3
    assert set(t_res[0]["streets"]) == {"东横巷", "北窄胡同"}

    elements.append({"type": "way", "id": 12, "nodes": [1, 5], "tags": {"highway": "service", "name": "南窄胡同"}})
    c_res = parse_intersections_from_overpass(elements, 39.9200, 116.4100, min_degree=3)
    assert len(c_res) == 1
    assert c_res[0]["type"] == "Crossroads"
    assert c_res[0]["degree"] == 4


def test_parse_panorama_response_detects_json_error():
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = 200
    resp.headers = {"content-type": "application/json;charset=utf-8"}
    resp.content = b'{"status": 402, "message": "No panorama data"}'
    resp.json.return_value = {"status": 402, "message": "No panorama data"}
    with pytest.raises(RuntimeError, match="No panorama data"):
        _parse_panorama_response(resp, 90)


def test_build_contact_sheet(tmp_path: Path):
    shots = [
        (0, Image.new("RGB", (320, 200), (200, 60, 60))),
        (90, Image.new("RGB", (320, 200), (60, 200, 60))),
        (180, Image.new("RGB", (320, 200), (60, 60, 200))),
        (270, Image.new("RGB", (320, 200), (200, 200, 60))),
    ]
    out = build_contact_sheet(shots, "Test Grid", tmp_path / "grid.jpg")
    assert out.exists()
    with Image.open(out) as im:
        assert im.width > 640
        assert im.height > 400


def test_server_check_capabilities_and_convert():
    caps = json.loads(server.check_capabilities())
    assert caps["version"] == "0.3.2"
    assert caps["osm_free"]["enabled"] is True
    assert set(caps["poi_providers"].keys()) == {
        "osm", "baidu", "amap", "tencent", "tianditu", "google", "mapbox",
        "here", "tomtom", "azure", "foursquare", "yandex", "kakao", "naver",
    }
    assert set(caps["streetview_providers"].keys()) == {
        "baidu", "google", "mapillary", "kartaview",
    }
    assert len(caps["deep_link_platforms"]) == 15

    conv = json.loads(server.convert_coords(39.9289, 116.4164, "CGCS2000", "BD09"))
    assert conv["input"]["crs"] == "WGS84"
    assert conv["output"]["crs"] == "BD09"
    for p in (
        "openstreetmap", "amap", "baidu_map", "tencent_map", "tianditu",
        "google_maps", "google_streetview", "apple_maps", "bing_maps",
        "here_wego", "yandex_maps", "kakao_map", "naver_map",
        "mapillary", "kartaview",
    ):
        assert p in conv["links"]


def test_provider_auto_selection(monkeypatch: pytest.MonkeyPatch):
    from geo_locator_mcp.providers import select_poi_provider, select_streetview_provider

    for env in (
        "BAIDU_MAPS_AK", "AMAP_KEY", "TENCENT_MAP_KEY", "TIANDITU_KEY",
        "GOOGLE_MAPS_API_KEY", "MAPBOX_TOKEN", "MAPILLARY_TOKEN",
        "HERE_API_KEY", "TOMTOM_API_KEY", "AZURE_MAPS_KEY",
        "FOURSQUARE_API_KEY", "YANDEX_MAPS_API_KEY",
        "KAKAO_REST_API_KEY", "NAVER_CLIENT_ID", "NAVER_CLIENT_SECRET",
    ):
        monkeypatch.delenv(env, raising=False)

    # Without any keys -> falls back to free OSM (POI) & free KartaView (streetview)
    assert select_poi_provider("auto", region="北京市东城区") == "osm"
    assert select_poi_provider("auto", region="Tokyo") == "osm"
    assert select_streetview_provider("auto", 39.9289, 116.4164) == "kartaview"
    assert select_streetview_provider("auto", 48.8566, 2.3522) == "kartaview"

    # Regional smart routing
    monkeypatch.setenv("KAKAO_REST_API_KEY", "demo")
    assert select_poi_provider("auto", region="Seoul, Korea") == "kakao"
    monkeypatch.setenv("YANDEX_MAPS_API_KEY", "demo")
    assert select_poi_provider("auto", region="Moscow, Russia") == "yandex"
    monkeypatch.setenv("HERE_API_KEY", "demo")
    assert select_poi_provider("auto", region="Berlin, Germany") == "here"
    monkeypatch.setenv("TOMTOM_API_KEY", "demo")
    assert select_poi_provider("auto", region="Berlin, Germany") == "here"
    monkeypatch.delenv("HERE_API_KEY")
    assert select_poi_provider("auto", region="Berlin, Germany") == "tomtom"

    # China & Global priority
    monkeypatch.setenv("TENCENT_MAP_KEY", "demo")
    assert select_poi_provider("auto", region="北京市东城区") == "tencent"
    monkeypatch.setenv("AMAP_KEY", "demo")
    assert select_poi_provider("auto", region="北京市东城区") == "amap"
    monkeypatch.setenv("BAIDU_MAPS_AK", "demo")
    assert select_poi_provider("auto", region="北京市东城区") == "baidu"
    monkeypatch.setenv("MAPBOX_TOKEN", "demo")
    assert select_poi_provider("auto", region="Paris, France") == "mapbox"
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "demo")
    assert select_poi_provider("auto", region="Paris, France") == "google"

    # Street-view auto routing with keys
    assert select_streetview_provider("auto", 39.9289, 116.4164) == "baidu"
    assert select_streetview_provider("auto", 48.8566, 2.3522) == "google"

    with pytest.raises(ValueError):
        select_poi_provider("nonexistent_map")
    with pytest.raises(ValueError):
        select_streetview_provider("nonexistent_sv", 39.9, 116.4)
