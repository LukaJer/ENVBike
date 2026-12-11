# EnvBike Development Summary (`main` Branch)

Running summary of implemented features, bug fixes, and architectural changes across `EnvBike` (root), `mda-server`, and `mda-publishers`.

---

## 1. Dashboard, Live Monitoring & Diagnostics (`mda-server`)
- **Live Instrument Dashboard & `devices.json` Integration**:
  - Replaced legacy campaign listing with a tabbed dashboard ([campaigns.html](file:///home/luka/Code/EnvBike/mda-server/templates/campaigns.html)) featuring top-level **Dashboard**, **Viewer**, **Alerts** (PIN-free), and **Settings** (PIN-locked, with **Map**, **Devices**, **Diagnostics**, and **Security** subtabs).
  - Added **Static Campaign Mode** (`mode`, `location_label`, `fixed_lat`, `fixed_lon` on `Campaign` with automatic SQLite `ALTER TABLE` startup migration, **Use Current GPS** helper, and GPS-warning suppression in static mode).
  - Added a unified **Campaign Viewer** tab (`GET /api/campaign/<id>/summary` + `/api/timeseries?campaign_id=`) with a campaign switcher (`Live (Rolling)` + recorded campaigns), overview metric chips (`Duration`, `Distance`, `Avg Speed`, `Field Tags` / `Static` location), clickable per-species summary stats table (`Min`, `Mean`, `P95`, `Max`, `Exceedances`, `Samples`), live-map-style species pill bar, interactive `420px` dual-axis plot (always-visible `0` baseline, Field Note vertical markers, readout interval badge, drag/wheel X-zoom, **Clip P99**, left Y-axis scroll scaling), and a synced square offline-capable Leaflet/MapLibre concentration map with bidirectional hover cursor.
  - Added **Settings → Devices** UI for editing `devices.json`, toggling **Dashboard Display** (`dashboard.show_stale_values` to keep last readings dimmed when an instrument is offline/in error), viewing live instrument mode badges, restarting `mdau_pub.service`/`mdau_server.service` (with passwordless `/etc/sudoers.d/envbike` setup in `install.sh`), running LAN discovery (`arp-scan --localnet` via `/api/network/scan`), sending Envea Modbus remote controls (`Measure`, `Stand-by`, `Ref Zero`, `Zero`, `Reset` via `/api/devices/envea/<sensor>/command`), and sending Grimm 11-D serial commands (`S\r`, `R\r`, `M\r`) with optional auto-restart on no-data timeout.
  - Added `/api/live` (`live_cache` + DB fallback) with per-instrument status badges (`OK`, `Warming up`, `Reference zero`, `Stand-by`, `Zero`, `Maintenance`, `Alarm: ...`, `ERROR`, `Disconnected`), live measured sample rates, automatic hiding (or optional dimmed display) of stale values when status is not `OK`, and an `#instruments-warning` banner + submit confirmation when starting a campaign with disconnected or warming-up instruments.
  - Added **High Concentration Alerts** (`alerts` config in `settings.json` + `/api/settings` + PIN-free **Alerts** tab): per-species enable toggles and limits, count or duration trigger modes with configurable cooldown (`recovery_count`/`recovery_seconds`) and spatial marker merging (`merge_radius_m`), unified two-column **Alert Actions** matrix (`map_actions` + `dashboard_actions`), and static Dashboard card/banner/border/audio alerts (`#live-alert-banner`, `#dashboard-alert-frame`).
  - Added **4-Digit PIN Lock** (`/api/auth/unlock`, `/api/auth/lock`, `/api/auth/pin`, Flask `session`) gating **Settings** (`Map`, `Devices`, `Diagnostics`, `Security`), including `/api/logs`, `/api/logs/prune`, `/api/terminal`, `/api/devices/*`, `/api/network/scan`, non-alert `POST /api/settings`, and **Tile Cache** (`/api/map-tiles/*`).
  - Added **Orphaned Campaign Recovery on Boot** (closes dangling `end=None` campaigns at their last measurement timestamp on startup with a dismissible `#recovered-campaigns-banner`) and **Disk Space & Retention Guard** (`storage` stats in `/api/logs`, `#low-disk-warning` when `< 10%` free, and PIN-gated `POST /api/logs/prune`).
- **Diagnostics Tab**:
  - Added live log viewer (`/api/logs`) with source filtering, error-only toggle, and DB size indicator.
  - Added embedded web shell (`/api/terminal`), enabled on LAN via `MDA_ENABLE_TERMINAL=1` in [mdau_server.service](file:///home/luka/Code/EnvBike/mda-server/mdau_server.service).
- **Date & Mobile UI Polish**:
  - Standardized date notation to `YYYY.MM.DD` across campaign cards, edit forms, and windrose overlays.
  - Improved mobile campaign card layout and start→end arrow alignment.

## 2. Map Visualization, Offline Maps & GPS Quality (`mda-server`)
- **Map UX & Auto-Fit / Focus**:
  - Live campaigns default to **Focus** mode enabled; finished campaigns auto-fit (`map.fitBounds`) to the recorded track.
  - Live campaigns expose species from enabled instruments in `devices.json` (plus any recorded species) without requiring a page reload as slower sensors come online.
- **Offline `.mbtiles` Vector & Raster Map Support**:
  - Added `mda-server/static/maps/` folder with Munich map (`planet_11.337_48.047_b531ac7e.mbtiles`, `20.88 MB`, `z0–z14` PBF).
  - Added `GET /api/offline-maps` and `GET /tiles/mbtiles/<map>/<z>/<x>/<y>.<ext>` in [server.py](file:///home/luka/Code/EnvBike/mda-server/server.py).
  - Integrated `maplibre-gl@4.7.1` + `@maplibre/maplibre-gl-leaflet` ([mbtiles-style.ts](file:///home/luka/Code/EnvBike/mda-server/static/src/mbtiles-style.ts), [index.ts](file:///home/luka/Code/EnvBike/mda-server/static/src/index.ts)) for offline **Color (`MBTiles`)** and **Grayscale (`MBTilesG`)** layers with smooth overzooming up to `z19`.
- **Settings Tab & Track Contrast**:
  - Added `settings.json` persistence (`/api/settings`) for default map layer, active `.mbtiles` selection with size/tile-count/editable descriptions, and track color palettes (`default`, `plasma`, `turbo`).
  - Added a dark track outline (`trackCasingPane` at `z-index: 399` below `overlayPane` in [index.ts](file:///home/luka/Code/EnvBike/mda-server/static/src/index.ts) and [gas-measurement-plotter.ts](file:///home/luka/Code/EnvBike/mda-server/static/src/gas-measurement-plotter.ts)) so yellow/amber concentration segments stay legible without overlapping neighboring segments when zoomed out, plus a `#track-loading` spinner pill ([index.html](file:///home/luka/Code/EnvBike/mda-server/templates/index.html)) and batch-level UI/pan updates (`onBatchPlotted()`, `hasMoreBacklog`) for fast live catch-up.
  - Added **Peak/Hotspot & Threshold-Exceedance Markers** on `/map/<id>` ([gas-measurement-plotter.ts](file:///home/luka/Code/EnvBike/mda-server/static/src/gas-measurement-plotter.ts), [index.ts](file:///home/luka/Code/EnvBike/mda-server/static/src/index.ts), [index.html](file:///home/luka/Code/EnvBike/mda-server/templates/index.html)): highlights above-threshold track sections with a crimson outer halo (`weight: 12`), places one `.section-alert-pin` (`!`) marker per triggered section (merging nearby markers within `merge_radius_m`), shows a `★` peak marker (`2` decimal places, `HH:MM`), renders a snoozable `#map-alert-banner` + pulsing `#map-alert-frame` on live campaigns only, and provides `HH:MM` + 2dp all-species popups (`/api/measurement/at`) on track clicks and slider scrubs ([gas-slider.ts](file:///home/luka/Code/EnvBike/mda-server/static/src/gas-slider.ts)).
- **Mock Testing (`mda-server`)**:
  - Added a 52.01 km `Munich Extended Loop` track to [mock_location_measurements.xml](file:///home/luka/Code/EnvBike/mda-server/tests/mock/mock_location_measurements.xml) and `--campaign` / `--track` CLI options to [mock_measurements.py](file:///home/luka/Code/EnvBike/mda-server/mock_measurements.py).
- **GPS Glitch Filtering**:
  - Added `GPS._is_plausible_fix()` ([gps.py](file:///home/luka/Code/EnvBike/mda-publishers/sensors/gps.py)) and `Interpolator.filter_plausible_locations()` ([interplator.py](file:///home/luka/Code/EnvBike/mda-server/util/interplator.py)) to reject `(0.0, 0.0)`, `NaN`/out-of-bounds, and `>100 m/s` jump spikes (with 3-fix recovery) for both live recording and historical campaign playback.

## 3. Sensor Publishers & Hardware Support (`mda-publishers`)
- **Envea + Grimm + UMB + Picarro Support**:
  - Added `devices.json`-driven startup ([publisher.py](file:///home/luka/Code/EnvBike/mda-publishers/publisher.py)) with `/dev/serial/by-id/...` paths, `EnveaAnalyzer` Modbus/TCP (`AC32e`, `O342e`, `CO12e` — CO only) full e-series bitmask status/mode/fault decoding (`0xB5`–`0xBA`) and remote controls (`0x89`), `Grimm11D` PM parsing + serial command polling, and `UMB` wind sensor improvements (including stripping trailing `\r\n` after UMB `EOT`).
  - Added `GPS` → system clock sync (`sudo -n date -s` + `hwclock -w`) and `time.monotonic()` extrapolation in `gps_time.py`.
  - Removed legacy scripts (`legacy/` and `mda-publishers/publish.py`) and simplified [mdau_server.service](file:///home/luka/Code/EnvBike/mda-server/mdau_server.service) (with `--graceful-timeout 3` / `TimeoutStopSec=5`) and [mdau_pub.service](file:///home/luka/Code/EnvBike/mda-publishers/mdau_pub.service) so only `WorkingDirectory` needs to be edited per installation.

## 4. Code Review & Critical/High Bug Fixes
- Conducted Round 1 & Round 3 multi-agent code reviews documented in [bugs.md](file:///home/luka/Code/EnvBike/bugs.md) and resolved **all 9 Critical and 35 High** bugs (including PIN rate-limiting, `0o600` atomic `settings.json` / `.flask_secret` + PBKDF2 `pin_hash` / `pin_epoch` / TTL, `HEAD /api/live/stream` semaphore fix, `POST`-only campaign mutations, cursor-paginated `/measurement/gas`, and per-plotter alert/snooze state):
  - **Backend**: Gated `/api/terminal`, disabled default `debug=True`, switched Gunicorn to `--workers 1 --threads 8` + SQLite `WAL`/`busy_timeout=5000`, uncapped `LocationMeasurement` queries during interpolation, fixed final wind-averaging bucket & circular heading mean, fixed `campaign_stats` / `plot_baselines` crashes on live/empty campaigns, and normalized timezone-aware ISO datetimes.
  - **Frontend**: Prevented hidden `GasMeasurementPlotter` instances from mutating the shared marker, fixed dropped first measurements & sub-second batch truncation, fixed screenshot mode on live campaigns / failed `/wind-mean`, and fixed MapLibre UMD bundling in Webpack.
  - **Publishers**: Stripped UTC `tzinfo` from local NMEA timestamps, eliminated 60s–6min blocking in `Grimm11D.read_measurements()`, hardened `LI7810Publisher` MQTT JSON parsing/reconnect/shutdown, added `GasPublisher` TCP reconnect + `\r\n` framing fix, and made all `connect()` loops `stop_event`-interruptible with `SIGTERM` handling in `publish.py`.
  - **Root Scripts**: Fixed `data_downloader.py` / `data_downloader_V2.py` crashes, fixed `gps_sync_time_utc.sh` UTC flag (`date -u -s`) + serial reading, and fixed `mmu_downloader_core.py` whole-second chunk alignment, `±15s` GPS buffer, and `"H2O-LI"` fallback.

## 5. Performance Optimizations & Real-Time Push Updates (SSE)
- **Frontend (`mda-server/static/`)**:
  - Switched map species polling to **lazy / active-only** creation & polling ([index.ts](file:///home/luka/Code/EnvBike/mda-server/static/src/index.ts)), pausing hidden plotters and only fetching `getBaseConcentration()` when a baseline species is selected.
  - Replaced per-segment `L.geoJson()` SVG layers + CSS `drop-shadow` with Leaflet's **Canvas renderer** (`L.canvas()`), lightweight `L.polyline` + dark casing polyline, and lazy click popups ([gas-measurement-plotter.ts](file:///home/luka/Code/EnvBike/mda-server/static/src/gas-measurement-plotter.ts), [livemap.css](file:///home/luka/Code/EnvBike/mda-server/static/src/livemap.css)).
  - Switched Webpack ([webpack.config.js](file:///home/luka/Code/EnvBike/mda-server/static/webpack.config.js)) to **`mode: 'production'`**, shrinking `bundle.js` from `1.59 MiB` to `1020 KiB`.
- **Backend (`mda-server/server.py`)**:
  - Updated `/api/network/scan` to search `/usr/sbin:/sbin:/usr/local/sbin` for `arp-scan` under systemd's minimal `PATH`.
  - Tuned SQLite PRAGMAs (`synchronous=NORMAL`, `cache_size=-16000`, `temp_store=MEMORY` alongside `WAL` and `busy_timeout=5000`).
  - Added thread-local read-only `.mbtiles` connection caching (`_get_mbtiles_conn`) keyed by `(path, mtime_ns)`.
  - Added `ix_log_datetime` and `ix_log_sensor_datetime` indexes on the `log` table.
  - Added batch JSON list ingestion to `POST /measurement/<type>` (single SQLite transaction per batch, backwards-compatible with single-dict payloads).
  - Refactored `/campaign/<id>/download` to stream CSV and JSON via `stream_with_context` + `.yield_per(500)` and skip `WindMeasurement` queries for CSV exports.
  - Added **Server-Sent Events (`GET /api/live/stream`)** backed by `threading.Condition` + `live_cache_version` (coalescing bursts, falling back to 2s `age_seconds` heartbeats) with `campaigns_version` & `settings_version` multi-phone live sync, `sse_semaphore = 8`, and Gunicorn `--threads 16` ([mdau_server.service](file:///home/luka/Code/EnvBike/mda-server/mdau_server.service)), wired in [campaigns.html](file:///home/luka/Code/EnvBike/mda-server/templates/campaigns.html) via `EventSource` with automatic polling fallback.
- **Publishers (`mda-publishers/publishers/`)**:
  - Added `requests.Session()` HTTP Keep-Alive in [base_publisher.py](file:///home/luka/Code/EnvBike/mda-publishers/publishers/base_publisher.py) (closed cleanly on shutdown) and thread-local `requests.Session()` in [logger.py](file:///home/luka/Code/EnvBike/mda-publishers/publishers/logger.py).
  - Added `_try_post_measurements_batch()` in `BasePublisher` and updated `EnveaPublisher`, `GrimmPublisher`, `GasPublisher`, and `LI7810Publisher` to send 1 batch `POST` per cycle.
- **Setup & Packaging**:
  - Added executable [install.sh](file:///home/luka/Code/EnvBike/install.sh) to bootstrap system dependencies (`apt-get`), submodules, both Python virtual environments, required runtime directories, and the Webpack frontend build cleanly on a new machine.
  - Replaced pinned `pip freeze` dumps in [mda-server/requirements.txt](file:///home/luka/Code/EnvBike/mda-server/requirements.txt) and [mda-publishers/requirements.txt](file:///home/luka/Code/EnvBike/mda-publishers/requirements.txt) with direct `>=` minimum dependencies, and added `"webpack": "^5.90.0"` to [package.json](file:///home/luka/Code/EnvBike/mda-server/static/package.json).
