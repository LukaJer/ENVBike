# AGENTS.md

This file provides guidance for AI coding agents working in the `/home/luka/Code/EnvBike` workspace.

> **Living Documentation**: Keep [SUMMARY.md](file:///home/luka/Code/EnvBike/SUMMARY.md), [TODO.md](file:///home/luka/Code/EnvBike/TODO.md), and [bugs.md](file:///home/luka/Code/EnvBike/bugs.md) updated as features are implemented, bugs are found/fixed, or architecture changes.

## Workspace Layout

The root directory is a git repository (branch `main`) with two git submodules (`mda-server` and `mda-publishers`), shared configuration files, and utility scripts:

- **`mda-publishers/`** (git submodule): Python sensor publishers that read data from gas, particulate matter (PM), wind, and GPS sensors and `POST` measurements to the local server (`http://127.0.0.1:5000/measurement/...`).
- **`mda-server/`** (git submodule): Flask + SQLAlchemy backend and TypeScript/Leaflet/MapLibre frontend (`static/src/`) for storing, visualizing, and serving campaign measurements.
- **Root configuration & documentation**:
  - `devices.json`: Authoritative device configuration (enabled flags, serial `/dev/serial/by-id/...` paths, Modbus IPs/ports, polling intervals, stale/offline thresholds) shared by `mda-publishers/publisher.py` and `mda-server/server.py`.
  - `settings.json`: Server & map settings (`map.default_layer`, `map.color_palette`, `map.active_mbtiles`, `map.mbtiles_descriptions`, etc.) read/written by `/api/settings`.
  - `SUMMARY.md`: Running summary of implemented features, fixes, and current system state.
  - `TODO.md`: Prioritized backlog with completion status and effort estimates.
  - `bugs.md`: Code review findings and fix status across all components.
- **Root scripts & tools**:
  - `csv_viewer.html`: Standalone local browser viewer for exported EnvBike CSVs (collapsible all-species stats, interactive time-series with advanced plot options & fullscreen mode, synced Leaflet concentration map, and Wind/Concentration roses).
  - `mock_gps.py`: Standalone mock GPS publisher using saved GPX/XML routes.
  - `install.sh`: Idempotent setup script for new PCs/Raspberry Pis (system packages, submodules, both Python venvs, `/etc/sudoers.d/envbike`, directories, and Webpack frontend build).

## Architecture & Data Flow

1. **Time Synchronization & GPS Glitch Filtering**:
   - Publishers rely on `mda-publishers/publishers/gps_time.py` (`gps_time`), initialized by `GpsPublisher` from NMEA `$GNRMC` sentences (`LocationMeasurementMessage.create_from_NMEA_RMC` outputs naive local `datetime`) and extrapolated via `time.monotonic()`.
   - `EnveaPublisher` and `GrimmPublisher` block on `gps_time.wait_for_gps_initialization()` during `start_up()`.
   - `GPS._is_plausible_fix()` (`mda-publishers/sensors/gps.py`) rejects `NaN`/out-of-bounds, `(0.0, 0.0)`, and `>100 m/s` jump spikes (recovering after 3 consistent fixes).
   - `Interpolator.filter_plausible_locations()` (`mda-server/util/interplator.py`) applies the same sanity filter when serving historical campaign data.
2. **Sensor Ingestion (`mda-publishers/`)**:
   - **Device-config driven (`publisher.py` / `publishers/main.py`)**: Reads `devices.json` and instantiates enabled publishers: `AC32ePublisher` (`NO`, `NO2`, `NOx`), `O342ePublisher` (`O3`), `CO12ePublisher` (`CO`) over Modbus/TCP (port `502`, `pymodbus`, with `0xB5`–`0xBA` bitmask status/fault decoding and `0x89` remote command polling), `GrimmPublisher` (`Grimm11D` over serial for `PM10`, `PM4`, `PM2.5`, `PM1`, with command polling & optional auto-restart on timeout), `GpsPublisher`, `WindPublisher` (`UMB`), and optional `GasPublisher` (Picarro CRDS).
   - All publishers inherit from `BasePublisher` (`threading.Thread`) and `POST` JSON payloads from `messages/` to `http://127.0.0.1:5000/measurement/{gas,wind,location,log}`.
3. **Server & Frontend (`mda-server/`)**:
   - Models live in `mda-server/models/` (`Campaign`, gas/wind/location/log models, `db` in `base_model.py`). SQLite DB (`mda-server/instance/measurements.db`) runs with `PRAGMA journal_mode=WAL`, `busy_timeout=5000`, `synchronous=NORMAL`, and `SQLALCHEMY_ENGINE_OPTIONS = {"pool_size": 16, "max_overflow": 8}`.
   - On startup, `create_app()` closes any orphaned `end=None` campaigns at their last recorded measurement timestamp (`RECOVERED_CAMPAIGNS`).
   - `mdau_server.service` runs Gunicorn `--workers 1 --threads 16` with `MDA_ENABLE_TERMINAL=1` so in-process `live_cache`, `state_versions`, and `sse_semaphore = 8` are shared across requests.
   - Dashboard UI (`templates/campaigns.html` shell + `templates/partials/*.html` + `static/css/dashboard.css` + `static/js/dashboard/{telemetry,diagnostics,devices,settings,viewer}.js`) includes top-level **Dashboard** (live telemetry with sample rates, optional dimmed stale values via `dashboard.show_stale_values`, Mobile/Static campaign start form, readiness warnings, active campaign sync, `#live-alert-banner`, compact row actions + `⋯` overflow menu), **Viewer** (live rolling or per-campaign stats via `/api/campaign/<id>/summary`, smart dual-axis time-series plot via `/api/timeseries`, and synced full-width Leaflet/MapLibre concentration map), **Alerts** (PIN-free alert threshold/action config), and PIN-locked **Settings** with **Map**, **Devices** (`devices.json` editor, Dashboard Display toggle, live mode badges, Envea Modbus controls, service restarts, `arp-scan` network scanner, Grimm 11-D serial controls), **Diagnostics** (`/api/logs`, `/api/logs/prune`, `/api/terminal`), and **Security** (`/api/auth/*` 4-digit PIN lock with salted PBKDF2-SHA256 `pin_hash`, `pin_epoch`, and `0o600` atomic `settings.json` writes) subtabs.
   - Map UI (`templates/index.html`, `static/src/`) uses Leaflet (`leaflet`, `leaflet-rotatedmarker`) and `maplibre-gl` (`4.7.1`) + `@maplibre/maplibre-gl-leaflet` to render online `OSM` tiles, optional PNG caches (`Local`/`LocalG`), and offline `.mbtiles` vector/raster maps (`MBTiles`/`MBTilesG` served from `static/maps/` via `/tiles/mbtiles/...`), plus cursor-paginated `/measurement/gas` (`X-Has-More`, `X-Next-Start`), `/api/measurement/at` all-species popups, and hotspot/cooldown/merge-radius alerts.
   - Supported species, ranges, units, and track color palettes (`default`, `plasma`, `turbo`) live in `mda-server/static/src/index.ts`, `gas-measurement-plotter.ts`, and `templates/index.html`.
4. **Data Export**:
   - `/campaign/<id>/download` streams CSV and JSON exports via `stream_with_context` + `.yield_per(500)`, matching gas/PM measurements to the nearest GPS fix and wind reading within 15 seconds for mobile campaigns, and using `fixed_lat`/`fixed_lon` (ignoring raw GPS fixes) for static campaigns.

## Common Commands

- **Bootstrap on a new PC / Raspberry Pi**:
  ```bash
  ./install.sh                  # Full install (apt, venvs, npm build)
  ./install.sh --no-apt         # Skip apt-get; use existing system Python/Node
  ```
- **Frontend type-check & build (`mda-server`)**:
  ```bash
  cd mda-server/static && ./node_modules/.bin/tsc --noEmit && npm run build
  ```
- **Run publishers (`mda-publishers`)**:
  ```bash
  cd mda-publishers && venv/bin/python publisher.py # devices.json-driven (Envea + Grimm + GPS + Wind)
  ```
- **Git status checks**:
  Check root repo and submodules before committing:
  ```bash
  git status && git -C mda-server status && git -C mda-publishers status
  ```

## Conventions & Notes

- **Adding a new gas/PM species**:
  1. Ensure the sensor driver emits `GasMeasurement` with the exact `type` string and `unit`.
  2. Add the species to `SPECIES` in `mda-server/static/src/index.ts` and `all_species` in `mda-server/templates/index.html`, then rebuild `bundle.js` (`npm run build`).
- **Offline `.mbtiles` maps**: Drop `.mbtiles` files into `mda-server/static/maps/` (gitignored) and select the active map + `MBTiles`/`MBTilesG` layer in the **Settings** tab. Note `maplibre-gl` must stay on `4.7.x` (UMD/CJS) for `@maplibre/maplibre-gl-leaflet` compatibility in Webpack.
- **Modbus drivers (`EnveaAnalyzer`)**: `AC32e`, `CO12e`, and `O342e` subclass `EnveaAnalyzer` (`mda-publishers/sensors/envea_analyzer.py`) and configure `MODBUS_FIELDS` with `MODBUS_WORD_SWAP = True`. `pymodbus` is imported lazily inside `EnveaAnalyzer.connect()`.
- **Keep submodule commits scoped**: Commit inside `mda-server/` and `mda-publishers/` first, then update the submodule pointers in the root `EnvBike` repository.
