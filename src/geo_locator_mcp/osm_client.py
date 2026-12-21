"""Key-free OpenStreetMap client using Nominatim and Overpass API."""

from __future__ import annotations

import os
from collections import defaultdict
from typing import Any

import httpx

from .coords import bearing_deg, compass_label, convert_coordinates, haversine_m, map_links

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]

DEFAULT_TIMEOUT = float(os.getenv("GEO_LOCATOR_TIMEOUT", "25"))
DEFAULT_USER_AGENT = os.getenv(
    "OSM_USER_AGENT", "geo-locator-mcp/0.1 (local-personal-research)"
)

# Category mapping for common visual landmark / "red wall" source lookups
LANDMARK_FILTERS: dict[str, list[tuple[str, str]]] = {
    "school": [("amenity", "school"), ("amenity", "college"), ("amenity", "university"), ("amenity", "kindergarten")],
    "hospital": [("amenity", "hospital"), ("amenity", "clinic")],
    "temple": [("amenity", "place_of_worship"), ("historic", "temple"), ("historic", "monastery")],
    "government": [("amenity", "townhall"), ("office", "government"), ("amenity", "police"), ("amenity", "courthouse")],
    "park": [("leisure", "park"), ("tourism", "attraction"), ("historic", "monument"), ("historic", "heritage")],
    "market": [("amenity", "marketplace"), ("shop", "greengrocer"), ("shop", "supermarket")],
}

HIGHWAY_REGEX = "^(residential|service|footway|living_street|pedestrian|unclassified|tertiary|alley|path)$"


def _headers() -> dict[str, str]:
    return {"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/json"}


async def overpass_query(ql: str, timeout: float = DEFAULT_TIMEOUT) -> dict[str, Any]:
    """Execute an Overpass QL query with multi-endpoint fallback."""
    errors: list[str] = []
    async with httpx.AsyncClient(timeout=timeout, headers=_headers(), follow_redirects=True) as client:
        for url in OVERPASS_ENDPOINTS:
            try:
                resp = await client.post(url, data={"data": ql})
                if resp.status_code == 200:
                    text = resp.text.strip()
                    if text.startswith("{"):
                        return resp.json()
                    errors.append(f"{url} -> HTTP 200 non-JSON response ({len(text)}B): {text[:120]}")
                    continue
                errors.append(f"{url} -> HTTP {resp.status_code}: {resp.text[:160]}")
            except Exception as exc:
                errors.append(f"{url} -> {type(exc).__name__}: {exc}")
    raise RuntimeError(
        "All Overpass API endpoints failed:\n" + "\n".join(errors)
    )


async def geocode_nominatim(
    query: str, limit: int = 5, country_codes: str | None = "cn"
) -> list[dict[str, Any]]:
    """Geocode a place/address using OpenStreetMap Nominatim (free, no key)."""
    params: dict[str, Any] = {
        "q": query,
        "format": "jsonv2",
        "limit": max(1, min(limit, 20)),
        "addressdetails": 1,
    }
    if country_codes:
        params["countrycodes"] = country_codes

    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT, headers=_headers(), follow_redirects=True) as client:
        resp = await client.get(NOMINATIM_URL, params=params)
        resp.raise_for_status()
        items = resp.json()

    results: list[dict[str, Any]] = []
    for item in items:
        lat = float(item["lat"])
        lng = float(item["lon"])
        glat, glng = convert_coordinates(lat, lng, "WGS84", "GCJ02")
        blat, blng = convert_coordinates(lat, lng, "WGS84", "BD09")
        results.append(
            {
                "display_name": item.get("display_name", ""),
                "type": item.get("type", ""),
                "category": item.get("category", ""),
                "osm_type": item.get("osm_type", ""),
                "osm_id": item.get("osm_id"),
                "boundingbox": item.get("boundingbox"),
                "coords": {
                    "wgs84": {"lat": round(lat, 6), "lng": round(lng, 6)},
                    "gcj02": {"lat": round(glat, 6), "lng": round(glng, 6)},
                    "bd09": {"lat": round(blat, 6), "lng": round(blng, 6)},
                },
                "links": map_links(lat, lng, "WGS84"),
            }
        )
    return results


def _element_lat_lng(el: dict[str, Any]) -> tuple[float, float] | None:
    if "lat" in el and "lon" in el:
        return float(el["lat"]), float(el["lon"])
    center = el.get("center")
    if center and "lat" in center and "lon" in center:
        return float(center["lat"]), float(center["lon"])
    return None


def _safe_overpass_str(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').strip()


async def resolve_area_bbox(area_name: str) -> tuple[float, float, float, float, str]:
    """Resolve an administrative area name to (south, west, north, east) bbox."""
    hits = await geocode_nominatim(area_name, limit=3, country_codes=None)
    if not hits:
        raise ValueError(f"Could not geocode area '{area_name}'.")
    best = hits[0]
    bb = best.get("boundingbox")
    if not bb or len(bb) != 4:
        raise ValueError(f"Area '{area_name}' has no bounding box.")
    south, north, west, east = (float(bb[0]), float(bb[1]), float(bb[2]), float(bb[3]))
    return south, west, north, east, best["display_name"]


def build_poi_overpass_query(
    bbox: tuple[float, float, float, float],
    keyword: str | None = None,
    category: str | None = None,
    limit: int = 30,
) -> str:
    s, w, n, e = bbox
    clauses: list[str] = []
    if category and category.lower() in LANDMARK_FILTERS:
        for k, v in LANDMARK_FILTERS[category.lower()]:
            if keyword:
                kw = _safe_overpass_str(keyword)
                clauses.append(f'nwr["{k}"="{v}"]["name"~"{kw}",i]({s},{w},{n},{e});')
            else:
                clauses.append(f'nwr["{k}"="{v}"]({s},{w},{n},{e});')
    elif keyword:
        kw = _safe_overpass_str(keyword)
        clauses.append(f'nwr["name"~"{kw}",i]({s},{w},{n},{e});')
    else:
        raise ValueError("Provide at least one of 'keyword' or valid 'category'.")

    body = "\n  ".join(clauses)
    return f"[out:json][timeout:25];\n(\n  {body}\n);\nout center {max(1, min(limit, 100))};"


async def search_osm_pois(
    area_name: str,
    keyword: str | None = None,
    category: str | None = None,
    limit: int = 25,
) -> dict[str, Any]:
    south, west, north, east, resolved = await resolve_area_bbox(area_name)
    ql = build_poi_overpass_query((south, west, north, east), keyword=keyword, category=category, limit=limit)
    data = await overpass_query(ql)
    items: list[dict[str, Any]] = []
    for el in data.get("elements", []):
        pt = _element_lat_lng(el)
        if pt is None:
            continue
        lat, lng = pt
        tags = el.get("tags", {})
        glat, glng = convert_coordinates(lat, lng, "WGS84", "GCJ02")
        blat, blng = convert_coordinates(lat, lng, "WGS84", "BD09")
        items.append(
            {
                "name": tags.get("name") or tags.get("name:zh") or "(unnamed)",
                "osm_type": el.get("type"),
                "osm_id": el.get("id"),
                "tags": {
                    k: v
                    for k, v in tags.items()
                    if k in {"amenity", "shop", "historic", "office", "leisure", "tourism", "addr:street", "addr:full", "addr:housenumber"}
                },
                "coords": {
                    "wgs84": {"lat": round(lat, 6), "lng": round(lng, 6)},
                    "gcj02": {"lat": round(glat, 6), "lng": round(glng, 6)},
                    "bd09": {"lat": round(blat, 6), "lng": round(blng, 6)},
                },
                "links": map_links(lat, lng, "WGS84"),
            }
        )
    return {
        "area_resolved": resolved,
        "bbox_wgs84": {"south": south, "west": west, "north": north, "east": east},
        "count": len(items),
        "items": items[:limit],
    }


def parse_intersections_from_overpass(
    elements: list[dict[str, Any]],
    center_lat: float,
    center_lng: float,
    min_degree: int = 3,
    limit: int = 25,
) -> list[dict[str, Any]]:
    """Pure topology parser: detect T-junctions / crossroads from Overpass road ways."""
    nodes: dict[int, tuple[float, float]] = {}
    ways: list[dict[str, Any]] = []

    for el in elements:
        if el.get("type") == "node" and "lat" in el and "lon" in el:
            nodes[int(el["id"])] = (float(el["lat"]), float(el["lon"]))
        elif el.get("type") == "way" and el.get("nodes"):
            ways.append(el)

    # For each node, track outgoing edges: (neighbor_id, way_name, highway_type, way_id)
    adj: dict[int, list[tuple[int, str, str, int]]] = defaultdict(list)
    for w in ways:
        w_id = int(w["id"])
        tags = w.get("tags", {})
        w_name = tags.get("name") or tags.get("name:zh") or "(unnamed alley)"
        hw = tags.get("highway", "unknown")
        nds = [int(n) for n in w.get("nodes", [])]
        for i in range(len(nds) - 1):
            a, b = nds[i], nds[i + 1]
            if a == b:
                continue
            adj[a].append((b, w_name, hw, w_id))
            adj[b].append((a, w_name, hw, w_id))

    results: list[dict[str, Any]] = []
    for nid, edges in adj.items():
        if nid not in nodes:
            continue
        # Deduplicate parallel edges to the exact same neighbor
        seen_neighbors: set[int] = set()
        unique_edges: list[tuple[int, str, str, int]] = []
        for nb, w_name, hw, w_id in edges:
            if nb in seen_neighbors or nb not in nodes:
                continue
            seen_neighbors.add(nb)
            unique_edges.append((nb, w_name, hw, w_id))

        degree = len(unique_edges)
        if degree < min_degree:
            continue

        nlat, nlng = nodes[nid]
        dist_m = haversine_m(center_lat, center_lng, nlat, nlng)
        branches: list[dict[str, Any]] = []
        street_names: set[str] = set()
        for nb, w_name, hw, _ in unique_edges:
            blat, blng = nodes[nb]
            brg = bearing_deg(nlat, nlng, blat, blng)
            street_names.add(w_name)
            branches.append(
                {
                    "name": w_name,
                    "highway": hw,
                    "bearing_deg": round(brg, 1),
                    "direction": compass_label(brg),
                }
            )
        branches.sort(key=lambda x: x["bearing_deg"])

        if degree == 3:
            jtype = "T-junction"
        elif degree == 4:
            jtype = "Crossroads"
        else:
            jtype = f"{degree}-way"

        glat, glng = convert_coordinates(nlat, nlng, "WGS84", "GCJ02")
        bdlat, bdlng = convert_coordinates(nlat, nlng, "WGS84", "BD09")
        results.append(
            {
                "node_id": nid,
                "type": jtype,
                "degree": degree,
                "distance_m": round(dist_m, 1),
                "streets": sorted(street_names),
                "branches": branches,
                "coords": {
                    "wgs84": {"lat": round(nlat, 6), "lng": round(nlng, 6)},
                    "gcj02": {"lat": round(glat, 6), "lng": round(glng, 6)},
                    "bd09": {"lat": round(bdlat, 6), "lng": round(bdlng, 6)},
                },
                "links": map_links(nlat, nlng, "WGS84"),
            }
        )

    results.sort(key=lambda x: x["distance_m"])
    return results[:limit]


async def find_intersections(
    lat: float,
    lng: float,
    input_crs: str = "WGS84",
    radius_m: int = 200,
    min_degree: int = 3,
    limit: int = 25,
) -> dict[str, Any]:
    wlat, wlng = convert_coordinates(lat, lng, input_crs, "WGS84")
    rad = max(30, min(int(radius_m), 1000))
    ql = f"""[out:json][timeout:25];
way["highway"~"{HIGHWAY_REGEX}"](around:{rad},{wlat:.6f},{wlng:.6f});
(._;>;);
out body;"""
    data = await overpass_query(ql)
    junctions = parse_intersections_from_overpass(
        data.get("elements", []),
        center_lat=wlat,
        center_lng=wlng,
        min_degree=max(3, min_degree),
        limit=limit,
    )
    return {
        "center_wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)},
        "radius_m": rad,
        "count": len(junctions),
        "intersections": junctions,
    }


async def find_nearby_landmarks(
    lat: float,
    lng: float,
    input_crs: str = "WGS84",
    radius_m: int = 250,
    categories: list[str] | None = None,
    limit: int = 30,
) -> dict[str, Any]:
    wlat, wlng = convert_coordinates(lat, lng, input_crs, "WGS84")
    rad = max(30, min(int(radius_m), 1500))
    chosen = [c.lower() for c in (categories or ["school", "hospital", "temple", "government", "park"])]
    clauses: list[str] = []
    for cat in chosen:
        for k, v in LANDMARK_FILTERS.get(cat, []):
            clauses.append(f'nwr["{k}"="{v}"](around:{rad},{wlat:.6f},{wlng:.6f});')
    if not clauses:
        raise ValueError(
            f"No valid categories in {chosen}. Valid: {sorted(LANDMARK_FILTERS)}"
        )
    ql = "[out:json][timeout:25];\n(\n  " + "\n  ".join(clauses) + "\n);\nout center 100;"
    data = await overpass_query(ql)

    items: list[dict[str, Any]] = []
    seen: set[tuple[str, int]] = set()
    for el in data.get("elements", []):
        key = (str(el.get("type")), int(el.get("id", 0)))
        if key in seen:
            continue
        seen.add(key)
        pt = _element_lat_lng(el)
        if pt is None:
            continue
        elat, elng = pt
        tags = el.get("tags", {})
        dist_m = haversine_m(wlat, wlng, elat, elng)
        brg = bearing_deg(wlat, wlng, elat, elng)
        items.append(
            {
                "name": tags.get("name") or tags.get("name:zh") or "(unnamed)",
                "distance_m": round(dist_m, 1),
                "direction": compass_label(brg),
                "bearing_deg": round(brg, 1),
                "tags": {
                    k: v
                    for k, v in tags.items()
                    if k in {"amenity", "office", "historic", "leisure", "tourism", "building", "wall"}
                },
                "coords_wgs84": {"lat": round(elat, 6), "lng": round(elng, 6)},
                "links": map_links(elat, elng, "WGS84"),
            }
        )
    items.sort(key=lambda x: x["distance_m"])
    return {
        "center_wgs84": {"lat": round(wlat, 6), "lng": round(wlng, 6)},
        "radius_m": rad,
        "categories": chosen,
        "count": len(items),
        "landmarks": items[:limit],
    }
