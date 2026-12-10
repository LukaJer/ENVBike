# TODO

- [ ] **Static Campaign Mode (No Map, Fixed Location)** *(TBD)*
  - Support starting/recording stationary campaigns at a fixed location (no GPS/map required, with fixed coordinates/location label and time-series focused view).

- [ ] **Campaign Time-Series & Chart Improvements** *(TBD)*
  - Add time-series charts for individual campaigns (not just the live rolling window).
  - Improve the time-series chart UI/usability and display the current readout/sampling interval.

- [ ] **Separate Alerts Tab (No PIN Required)** *(Est. 1 hr)*
  - Expose the High Concentration Alerts configuration in its own top-level **Alerts** tab in the UI so thresholds and alert toggles can be viewed and adjusted without entering the Settings PIN.

- [ ] **Rename `mda-publishers/main.py` to `publisher.py`** *(Est. 15 mins)*
  - Rename `mda-publishers/main.py` → `mda-publishers/publisher.py` and update `mdau_pub.service`, `publishers/main.py`, `README.md`, `SUMMARY.md`, and `AGENTS.md`.
 - [ ] **fix PW requirement for restarting services** 

- [x] **Grimm 11-D Serial Controls in Device Config UI** *(Est. 1 hr)*
  - Added options/controls in the Settings → Devices UI to send serial commands to Grimm 11-D (`S\r` Stop, `R\r` Run/Restart measurement, `M\r` Mass mode) via `/api/devices/grimm/command` + publisher polling, and optional auto-send `R\r` if no mass data arrives after a configurable timeout.

- [ ] **Keep Screen Awake on Phones (Wake Lock)** *(Est. 1–2 hrs)*
  - Add a "Keep Screen Awake" toggle on the Dashboard and Live Map using `navigator.wakeLock.request('screen')` (with `visibilitychange` re-acquire) when in a secure context (HTTPS), plus a muted looping `<video>` fallback for plain HTTP LAN access.

- [x] **Orphaned Campaign Recovery on Boot** *(Est. 1 hr)*
  - On server startup, detects any dangling `end=None` campaigns left open after an unexpected RPi reboot/power loss, closes them at their last recorded measurement timestamp, logs the recovery, and displays a dismissible notice on the Dashboard.

- [x] **Disk Space & Retention Guard** *(Est. 1–2 hrs)*
  - Displays free disk space in Diagnostics (`Disk: X GB free (Y%) · DB: Z MB`), warns on the Dashboard when free space drops below `10%`, and provides a PIN-protected `POST /api/logs/prune` control in Diagnostics.

- [x] **Rolling Time-Series Chart** *(Est. 2–3 hrs)*
  - Add a collapsible mini-plot (last 5–15 minutes of the selected species) on the Dashboard or Live Map so concentration spikes remain visible when stationary.

- [ ] **GeoJSON / GPX Export & Campaign Summary** *(Est. 2 hrs)*
  - Add `.geojson` and `.gpx` export formats alongside CSV/JSON in `/campaign/<id>/download`, and display per-campaign summary stats (min, mean, p95, peak, exceedance count) in the Campaigns table.

- [ ] **Ride Telemetry Pill** *(TBD)*
  - Show live speed (`km/h`), distance covered (`km`), elapsed ride time, and current wind vector arrow directly on `/map/<id>`.

- [x] **Quick Field Notes / Event Pins** *(TBD)*
  - Add a "Drop Tag" button on the Live Map / Dashboard (e.g. *Truck*, *Construction*, *Tunnel*, *Custom note*) saved with timestamp + GPS and rendered as pins along the campaign track.

- [x] **Device Configuration & Service Control from UI** *(Est. 2–3 hrs)*
  - Edit `devices.json` settings directly from the Settings tab (enable/disable devices, ports/IPs, intervals, stale/offline thresholds).
  - Add dedicated controls to restart the publisher and server processes from the UI *(web terminal already implemented in Diagnostics)*.

- [x] **High Concentration Alerts & Peak/Hotspot Markers** *(Est. 3–4 hrs)*
  - Added threshold configuration in the Settings tab (`settings.json` + `/api/settings`: per-species enable toggles and limits, global toggle, count or duration trigger mode, and live map alert actions).
  - Flashes instrument cards and exceeded species channels + `#live-alert-banner` on the Dashboard, and displays a snoozable `#map-alert-banner`, pulsing `#map-alert-frame`, and optional 3× audio beep / auto-jump on `/map/<id>`.
  - Highlights above-threshold track sections with a crimson outer halo, places one `!` marker per triggered section, and shows a `★` peak marker (`2` decimal places, `HH:MM`) for the selected species on `/map/<id>`.

- [x] **Auto-Fit Map to Finished Campaign Route**
  - When viewing a finished campaign on `/map/<id>`, automatically fit the map bounds (`map.fitBounds(...)`) to the recorded route instead of centering on the default coordinates.

- [x] **Map Layer Caching Settings**
  - Added Settings tab with default map layer (`OSM`, `MBTiles`, `MBTilesG`, `Local`, `LocalG`) and track color palette (`default`, `plasma`, `turbo`).

- [x] **Offline Maps (Munich MBTiles Support)**
  - Added `static/maps/*.mbtiles` serving (`/tiles/mbtiles/...`, `/api/offline-maps`), `maplibre-gl-leaflet` vector/raster rendering (`MBTiles` / `MBTilesG`), Munich map (`planet_11.337_48.047_b531ac7e.mbtiles`), and Settings selector with size/description.

- [x] **Campaign Start & Map Readiness Warnings** *(Est. 1–2 hrs)*
  - Show warnings on the map view and when starting a campaign if any enabled instruments or GPS are not ready yet (e.g., disconnected, warming up, reference zero, or no GPS fix).

- [x] **Real-Time Push Updates (SSE)**
  - Replaced `/api/live` polling in `campaigns.html` with Server-Sent Events (`EventSource` on `/api/live/stream` with automatic polling fallback) pushed immediately when `POST /measurement/<type>` or `/enable-measurements/<enable>` updates state.

- [x] **RTC Battery & GPS Hardware Clock Sync** *(Est. 20–30 mins)*
  - Run `sudo -n hwclock -w` right after `sudo -n date -s` in `GpsPublisher._sync_system_time_once()` (`mda-publishers/publishers/gps_publisher.py`) so the RPi RTC hardware chip stays synced to GPS.
  - Optionally add a timeout/flag to `gps_time.wait_for_gps_initialization()` so `EnveaPublisher` and `GrimmPublisher` can start using RTC time indoors before a GPS fix arrives.

- [x] **Performance Improvements**
  - Lazy active-only species polling, Leaflet Canvas renderer + dark casing polylines + lazy popups, production Webpack build (`1020 KiB`), SQLite PRAGMA tuning + `log` indexes, thread-local `.mbtiles` connection cache, batch ingestion + `requests.Session` Keep-Alive, streaming exports, and SSE push updates.
