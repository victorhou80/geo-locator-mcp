---
name: geo-locator
description: 使用 geo-locator-mcp 进行照片地理位置排查与街景核验。适用于“这是哪里 / 帮我定位街景 / 找某地标背后的交叉巷子”等任务。
---

# Geo-Locator 漏斗式定位规范

不要凭空猜测或编造精确门牌号。始终按以下漏斗流程推进：

1. **检查可用能力**：先调用 `check_capabilities`，确认哪些地图/街景源已配置 Key（支持 14 个 POI 源与 4 个街景源：百度/高德/腾讯/天地图/Google/Mapbox/HERE/TomTom/Azure/Foursquare/Yandex/Kakao/Naver/OSM，街景支持百度/Google/Mapillary/KartaView）。无密钥时可直接使用 `osm_*`、`kartaview` 与 15 平台跳转链接。
2. **提取硬视觉线索**：只列出画面中能确实看到的客观要素（墙体材质/颜色/护栏、电线杆与凸面镜位置、道路宽度、丁字或十字路口、宣传栏/雨棚/空调罩样式、光线方向）。
3. **POI 与地标缩圈**：
   - 有用户锚点（如“东城区菜市场”）时，优先调用统一的 `search_poi(provider="auto")` 或 `osm_search_pois(area_name=..., category="market")` 列出候选地点。
   - 对候选地点调用 `osm_find_nearby_landmarks`，筛选周边存在红墙高发来源（`school` / `hospital` / `temple` / `government` / `park`）的点位。
4. **路网拓扑过滤**：对筛选出的候选点调用 `osm_find_intersections`，重点匹配与线索吻合的 `T-junction`（丁字路口）或 `Crossroads`（十字路口）及巷道走向。
5. **街景视觉核验（有任意街景 Key 时）**：调用统一的 `fetch_streetview(provider="auto")`（国内优先百度全景，海外优先 Google Street View / Mapillary），查看带角度拼图对比墙体、路口、建筑高度和设施；未覆盖的窄巷要明确标注“街景无覆盖”。
6. **诚实汇报证据等级**：
   - **已核验**：街景/多要素完全匹配 → 给出坐标（WGS84/GCJ02/BD09）与多平台地图链接。
   - **高概率候选**：POI + 红墙机构 + 路网拓扑匹配，但缺少街景图验证 → 列出前 3–5 个候选点及待核对链接。
   - **证据不足**：明确指出缺少哪些锚点（例如菜市场名、主干道/地铁站），不要编造地址。
