# Contributing to geo-locator-mcp

Thanks for helping make `geo-locator-mcp` work across even more maps and regions!

## Adding a new Map / POI / Street-View Provider

The codebase uses a unified registry in `src/geo_locator_mcp/providers.py`, so adding a new provider typically takes **~40–60 lines**:

1. Create `src/geo_locator_mcp/<provider>_client.py`:
   - Read API key from an explicit environment variable (e.g. `MYMAP_API_KEY`).
   - Accept optional `location=(lat, lng)` + `input_crs` and convert via `coords.convert_coordinates(...)`.
   - Normalize results to include `name`, `address`, `coords` (`wgs84`, `gcj02`, `bd09`), and `links` (`coords.map_links(...)`).
2. Register the provider in `src/geo_locator_mcp/providers.py`:
   - Add its name to `POI_PROVIDERS` or `STREETVIEW_PROVIDERS`.
   - Add a readiness entry in `provider_status()`.
   - Add it to the regional auto-selection order in `select_poi_provider()` / `select_streetview_provider()`.
   - Dispatch to your client in `unified_search_poi()` / `unified_fetch_streetview()`.
3. Update `.env.example`, `README.md`, `README_CN.md`, and add unit tests in `tests/test_geo_locator.py`.

## Running Tests

```bash
pip install -e . pytest
pytest -v
```

Please make sure no API keys, `.env` files, or personal paths are committed.
