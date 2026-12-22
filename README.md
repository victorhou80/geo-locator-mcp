<!-- mcp-name: io.github.victorhou80/geo-locator-mcp -->
<div align="center">

# 🌍 geo-locator-mcp

**One MCP server for 14 POI providers, 4 street-view sources (2 free / no API key), road-network intersection topology, automatic China CRS conversion, and 15 map deep-links.**

[![PyPI version](https://img.shields.io/pypi/v/geo-locator-mcp.svg)](https://pypi.org/project/geo-locator-mcp/)
[![Glama MCP server](https://glama.ai/mcp/servers/victorhou80/geo-locator-mcp/badges/score.svg)](https://glama.ai/mcp/servers/victorhou80/geo-locator-mcp)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-green.svg)](https://www.python.org/)
[![CI](https://github.com/victorhou80/geo-locator-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/victorhou80/geo-locator-mcp/actions/workflows/ci.yml)
[![MCP Ready](https://img.shields.io/badge/MCP-Compatible-purple.svg)](https://modelcontextprotocol.io/)
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-victorhou80-geo-locator-mcp-fc1e5cf7/badge.svg)](https://www.tensorblock.co/mcp/servers/github-victorhou80-geo-locator-mcp-fc1e5cf7)


![geo-locator-mcp banner](assets/social_banner.jpg)

[**English**](README.md) | [**简体中文**](README_CN.md)

</div>

---

Works out of the box with **Claude Desktop, Claude Code, Cursor, Windsurf, Cline, Codex, Antigravity**, and any MCP-compatible agent — **even with zero API keys**.

### Live Street-View Contact Sheets (fetched with zero API keys via KartaView)

| London — Piccadilly Circus (`51.5100, -0.1347`) |
| :---: |
| ![London Piccadilly Circus Street View Grid](assets/demo_london.jpg) |

| New York — Times Square (`40.7580, -73.9855`) | Paris — Arc de Triomphe (`48.8738, 2.2950`) |
| :---: | :---: |
| ![NYC Times Square Street View Grid](assets/demo_nyc.jpg) | ![Paris Arc de Triomphe Street View Grid](assets/demo_paris.jpg) |

---

## Why `geo-locator-mcp`?

Most map MCP servers wrap a single vendor. Real-world geolocation and OSINT workflows break when:
- **Official Baidu/Amap MCPs** don't return stitched **Baidu Panorama v2** static street-view grids for multimodal LLMs;
- **Global map servers** ignore China's `WGS-84 / CGCS2000 ↔ GCJ-02 ↔ BD-09` offsets (which shift coordinates by 300–600 m);
- **Photo-location clues** like *"two intersecting alleys behind a market next to a red-wall school"* need **road-network topology (T-junction / crossroads)**, not just keyword search.

`geo-locator-mcp` unifies all of that behind **11 clean MCP tools** + a ready-to-use **verification Skill** (`skill/geo-locator/SKILL.md`).

---

## Supported Platforms (14 POI + 4 Street View + 15 Deep-Links)

| Platform | Region | CRS | POI API | Street View API | Deep-Link | Env Var |
| --- | --- | --- | :---: | :---: | :---: | --- |
| **OpenStreetMap** | Global (**free**) | WGS-84 | ✅ Overpass + Nominatim | — | ✅ | None |
| **KartaView** | Global (**free**) | WGS-84 | — | ✅ v2.0 + bad-frame filter | ✅ | None |
| **Baidu Maps** | China | BD-09 | ✅ Place v2 | ✅ Panorama v2 grid | ✅ | `BAIDU_MAPS_AK` |
| **Amap (Gaode)** | China | GCJ-02 | ✅ Place v3 | — | ✅ | `AMAP_KEY` |
| **Tencent Maps** | China | GCJ-02 | ✅ Place v1 | — | ✅ | `TENCENT_MAP_KEY` |
| **Tianditu** | China (official) | CGCS2000 | ✅ v2 Search | — | ✅ | `TIANDITU_KEY` |
| **Google Maps** | Global | WGS-84 | ✅ Places | ✅ Street View Static | ✅ (+SV) | `GOOGLE_MAPS_API_KEY` |
| **Mapbox** | Global | WGS-84 | ✅ Geocoding v6 | — | — | `MAPBOX_TOKEN` |
| **Mapillary** | Global (open) | WGS-84 | — | ✅ Graph API | ✅ | `MAPILLARY_TOKEN` |
| **HERE Maps** | Global | WGS-84 | ✅ v1 Discover | — | ✅ | `HERE_API_KEY` |
| **TomTom** | Global | WGS-84 | ✅ Search v2 | — | — | `TOMTOM_API_KEY` |
| **Azure Maps (Bing)** | Global | WGS-84 | ✅ Fuzzy Search | — | ✅ (Bing) | `AZURE_MAPS_KEY` |
| **Foursquare** | Global | WGS-84 | ✅ Places v3 | — | — | `FOURSQUARE_API_KEY` |
| **Yandex Maps** | RU / CIS / Global | WGS-84 | ✅ Geocoder | — | ✅ | `YANDEX_MAPS_API_KEY` |
| **Kakao Local** | South Korea | WGS-84 | ✅ Keyword v2 | — | ✅ | `KAKAO_REST_API_KEY` |
| **Naver Cloud** | South Korea | WGS-84 | ✅ Geocoding v2 | — | ✅ | `NAVER_CLIENT_ID` + `NAVER_CLIENT_SECRET` |
| **Apple Maps** | Global | WGS-84 | — | — | ✅ | None |

### Smart Regional Auto-Routing (`provider="auto"`)
- **POI**: China prefers `baidu → amap → tencent → tianditu → google → here → tomtom → azure → osm`; Korea prefers `kakao → naver → google → ...`; Russia/CIS prefers `yandex → here → google → ...`; Global prefers `google → mapbox → here → tomtom → azure → foursquare → yandex → osm`.
- **Street View**: China prefers `baidu → mapillary → google → kartaview`; Global prefers `google → mapillary → kartaview`.

---

## Quick Start

### Option 1: One-line `uvx` (recommended)
```json
{
  "mcpServers": {
    "geo-locator": {
      "command": "uvx",
      "args": ["geo-locator-mcp"]
    }
  }
}
```

Or install from PyPI / GitHub:
```bash
pip install geo-locator-mcp
```

### Option 2: Run locally
```bash
git clone https://github.com/victorhou80/geo-locator-mcp.git
cd geo-locator-mcp
pip install -e .
cp .env.example .env   # optional — works immediately with no keys!
```

See [`examples/mcp_config.json`](examples/mcp_config.json) and [`examples/mcp_config_combo.json`](examples/mcp_config_combo.json) for ready-to-paste client configs.

---

## MCP Tools (11)

| Tool | Key Required | Description |
| --- | :---: | --- |
| `check_capabilities` | No | Inspect configured providers, CRS, and output path |
| `convert_coords` | No | `WGS84 (CGCS2000) ↔ GCJ02 ↔ BD09` conversion + 15 map deep-links |
| `measure_distance_m` | No | Great-circle distance in meters (mixed CRS supported) |
| `osm_geocode` | No | Worldwide Nominatim geocoding |
| `osm_search_pois` | No | Overpass POI search with 3-endpoint auto-fallback |
| `osm_find_intersections` | No | Road-network topology detector (`T-junction` / `Crossroads`, alley names & bearings) |
| `osm_find_nearby_landmarks` | No | Find nearby `school`, `hospital`, `temple`, `government`, `park`, `market` |
| `search_poi` | Optional | Unified search across all 14 providers (`provider="auto"` or explicit) |
| `fetch_streetview` | Optional | Unified street-view fetcher & contact-sheet stitcher (`baidu`, `google`, `mapillary`, `kartaview`) |
| `search_china_poi` | Optional | Backward-compatible alias for `search_poi` |
| `fetch_baidu_panorama` | `BAIDU_MAPS_AK` | Direct Baidu Panorama v2 multi-heading grid fetcher |

### Example Prompts
- *"Use `geo-locator` to fetch a street-view grid around Piccadilly Circus (`51.5100, -0.1347`)."*
- *"Find all T-junctions and nearby schools/temples within 200 m of `39.9277, 116.4106`."*
- *"Convert WGS84 `39.9277, 116.4106` to GCJ02 and BD09 and give me map links."*

---

## Reusable Geolocation Skill
Copy [`skill/geo-locator/SKILL.md`](skill/geo-locator/SKILL.md) into your agent's skills directory to enforce a disciplined **funnel workflow**: extract objective visual clues → narrow candidates via POI/landmarks → filter road intersections → verify with street-view grids → report honest confidence levels (never hallucinate addresses).

---

## Glama MCP Listing

Browse tools, check the quality score, or try `geo-locator-mcp` online with [MCP Inspector](https://glama.ai/mcp/inspector) on the [Glama MCP Server listing](https://glama.ai/mcp/servers/victorhou80/geo-locator-mcp).

[![geo-locator-mcp MCP server](https://glama.ai/mcp/servers/victorhou80/geo-locator-mcp/badges/card.svg)](https://glama.ai/mcp/servers/victorhou80/geo-locator-mcp)

---

## Contributing & License
Adding a new map provider (e.g. Panoramax, Apple MapKit Server API, 2GIS, Yahoo! Japan) takes ~40–60 lines — see [`CONTRIBUTING.md`](CONTRIBUTING.md).

Released under the [MIT License](LICENSE).
