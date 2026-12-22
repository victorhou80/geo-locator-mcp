<div align="center">

# 🌍 geo-locator-mcp

**一套 MCP 统一适配全球与中国 14 个 POI 源、4 个街景图像源（含免 Key 的 KartaView + 百度全景静态图 v2）、路网交叉口拓扑分析、WGS84/CGCS2000/GCJ02/BD09 自动纠偏，以及 15 个地图平台一键跳转链接。**

[![PyPI version](https://img.shields.io/pypi/v/geo-locator-mcp.svg)](https://pypi.org/project/geo-locator-mcp/)
[![Glama MCP server](https://glama.ai/mcp/servers/victorhou80/geo-locator-mcp/badges/score.svg)](https://glama.ai/mcp/servers/victorhou80/geo-locator-mcp)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-green.svg)](https://www.python.org/)
[![CI](https://github.com/victorhou80/geo-locator-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/victorhou80/geo-locator-mcp/actions/workflows/ci.yml)
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-victorhou80-geo-locator-mcp-fc1e5cf7/badge.svg)](https://www.tensorblock.co/mcp/servers/github-victorhou80-geo-locator-mcp-fc1e5cf7)


![geo-locator-mcp banner](assets/social_banner.jpg)

[**English**](README.md) | [**简体中文**](README_CN.md)

</div>

---

开箱即用，支持 **Claude Desktop、Claude Code、Cursor、Windsurf、Cline、Codex、Antigravity** 等所有兼容 MCP 的平台——**不填任何 API Key 也能立刻跑起来**。

### 实测免 Key 街景拼图（KartaView 自动抓取 + 损坏帧过滤）

| 伦敦 · 皮卡迪利广场 (`51.5100, -0.1347`) |
| :---: |
| ![London Piccadilly Circus Street View Grid](assets/demo_london.jpg) |

| 纽约 · 时代广场 (`40.7580, -73.9855`) | 巴黎 · 凯旋门环岛 (`48.8738, 2.2950`) |
| :---: | :---: |
| ![NYC Times Square Street View Grid](assets/demo_nyc.jpg) | ![Paris Arc de Triomphe Street View Grid](assets/demo_paris.jpg) |

---

## 已适配平台总览（14 POI + 4 街景 + 15 跳转链接）

| 平台 | 区域 | 坐标系 | POI API | 街景 API | 跳转链接 | 环境变量 |
| --- | --- | --- | :---: | :---: | :---: | --- |
| **OpenStreetMap** | 全球（**免 Key**） | WGS-84 | ✅ Overpass + Nominatim | — | ✅ | 无需 Key |
| **KartaView** | 全球（**免 Key**） | WGS-84 | — | ✅ v2.0 + 坏帧过滤 | ✅ | 无需 Key |
| **百度地图** | 中国 | BD-09 | ✅ Place v2 | ✅ Panorama v2 拼图 | ✅ | `BAIDU_MAPS_AK` |
| **高德地图（Amap）** | 中国 | GCJ-02 | ✅ Place v3 | — | ✅ | `AMAP_KEY` |
| **腾讯位置服务** | 中国 | GCJ-02 | ✅ Place v1 | — | ✅ | `TENCENT_MAP_KEY` |
| **天地图** | 中国（官方） | CGCS2000 | ✅ v2 Search | — | ✅ | `TIANDITU_KEY` |
| **Google Maps** | 全球 | WGS-84 | ✅ Places | ✅ Street View Static | ✅（含街景） | `GOOGLE_MAPS_API_KEY` |
| **Mapbox** | 全球 | WGS-84 | ✅ Geocoding v6 | — | — | `MAPBOX_TOKEN` |
| **Mapillary** | 全球（开源） | WGS-84 | — | ✅ Graph API | ✅ | `MAPILLARY_TOKEN` |
| **HERE Maps** | 全球 | WGS-84 | ✅ v1 Discover | — | ✅ | `HERE_API_KEY` |
| **TomTom** | 全球 | WGS-84 | ✅ Search v2 | — | — | `TOMTOM_API_KEY` |
| **Azure Maps (Bing)** | 全球 | WGS-84 | ✅ Fuzzy Search | — | ✅（Bing） | `AZURE_MAPS_KEY` |
| **Foursquare** | 全球 | WGS-84 | ✅ Places v3 | — | — | `FOURSQUARE_API_KEY` |
| **Yandex Maps** | 俄语区/全球 | WGS-84 | ✅ Geocoder | — | ✅ | `YANDEX_MAPS_API_KEY` |
| **Kakao Local** | 韩国 | WGS-84 | ✅ Keyword v2 | — | ✅ | `KAKAO_REST_API_KEY` |
| **Naver Cloud** | 韩国 | WGS-84 | ✅ Geocoding v2 | — | ✅ | `NAVER_CLIENT_ID` + `NAVER_CLIENT_SECRET` |
| **Apple Maps** | 全球 | WGS-84 | — | — | ✅ | 无需 Key |

## 快速接入（PyPI 一行 `uvx` 配置）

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

也可以直接 `pip install geo-locator-mcp`。

需要填写国内或海外商业地图 API Key 时，参考 [`.env.example`](.env.example) 填入对应环境变量即可。

## 配套定位 Skill
仓库内置 [`skill/geo-locator/SKILL.md`](skill/geo-locator/SKILL.md)，引导大模型严格按“提取客观视觉线索 → POI/地标缩圈 → 路网交叉口拓扑过滤 → 街景拼图核验 → 输出证据等级（不编造门牌号）”流程执行。

## 贡献与开源协议
欢迎按 [`CONTRIBUTING.md`](CONTRIBUTING.md) 提交新的地图适配器（如 Panoramax、2GIS、Apple MapKit Server API 等）。基于 [MIT License](LICENSE) 开源。
