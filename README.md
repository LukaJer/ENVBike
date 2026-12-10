# EnvBike (Mobile Data Acquisition Unit)

EnvBike is a mobile environmental monitoring system (Mobile Data Acquisition Unit / MDAU) designed to collect, store, visualize, and export geolocated air-quality and meteorological measurements from a bicycle or mobile platform (typically running on a Raspberry Pi).

## Repository Structure

```text
EnvBike/
├── devices.json             # Central device enable/disable, connection & interval config
├── settings.json            # Server, map, alert & PIN security settings (untracked)
├── install.sh               # Idempotent setup script (apt, submodules, venvs, npm build)
├── mock_gps.py              # Standalone mock GPS publisher using saved GPX routes
├── mda-publishers/          # Sensor acquisition & HTTP publishers (git submodule)
└── mda-server/              # Flask backend, SQLite storage & Leaflet/MapLibre UI (git submodule)
```

---

## Configuration (`devices.json`)

All instruments are configured in [`devices.json`](devices.json) at the workspace root:
- Set `"enabled": true` or `"enabled": false` per device (`AC32e`, `O342e`, `CO12e`, `Grimm11D`, `Picarro`, `GPS`, `Wind`).
- `mda-publishers/publisher.py` only starts enabled devices.
- The dashboard (`http://127.0.0.1:5000`) only displays enabled devices (while the map view shows whatever species exist in a campaign's recorded data).
- `mda-server/mock_measurements.py` also respects `devices.json`.

---

## Setup & Virtual Environments

Quick bootstrap on a new PC or Raspberry Pi:

```bash
./install.sh            # Full install (apt, submodules, venvs, directories, webpack build)
./install.sh --no-apt   # Skip apt-get; use existing system Python/Node
```

Or set up each component manually:

### 1. Server (`mda-server/`)

```bash
cd mda-server
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
```

> **Arch Linux / Python 3.13+ note**: If `pip install -r requirements.txt` fails compiling older pinned packages (like `matplotlib==3.9.2`), install the direct dependencies unpinned so `pip` uses prebuilt wheels:
> ```bash
> ./venv/bin/pip install flask flask-sqlalchemy gunicorn matplotlib numpy scipy requests windrose pytest
> ```

### 2. Publishers (`mda-publishers/`)

```bash
cd mda-publishers
python3 -m venv venv
./venv/bin/pip install -r requirements.txt pymodbus
```

*(Note: `pymodbus` is required for the Envea Modbus/TCP analyzers.)*

---

## Running the System

### Start the Server

```bash
cd mda-server
./venv/bin/python server.py
```

The web UI and API will be available at **`http://127.0.0.1:5000`** (or `http://<device-ip>:5000` on the local network).

For production (systemd / `mdau_server.service` — must use `--workers 1` so in-memory `live_cache` and SSE state are shared):
```bash
cd mda-server
./venv/bin/gunicorn --workers 1 --threads 16 --bind 0.0.0.0:5000 'server:create_app()'
```

### Start the Publishers (Real Hardware)

```bash
cd mda-publishers
./venv/bin/python publisher.py
```

### Run with Mock Measurements (Testing Without Hardware)

In a second terminal (while `server.py` is running):
```bash
cd mda-server
./venv/bin/python mock_measurements.py
# Optional: automatically start a campaign and pick a GPX track
./venv/bin/python mock_measurements.py --campaign "Munich Loop Test" --track "Munich Extended Loop"
```

### Mock GPS Only (Real Instruments Without GNSS)

To read real data from enabled instruments while mocking GPS coordinates (defaulting to the GPX routes in `mda-server/tests/mock/mock_location_measurements.xml`) and GPS time (from system time):
```bash
cd mda-publishers
./venv/bin/python publisher.py --mock-gps
# Optional: select a specific track or fallback synthetic mode (circle/walk/static)
./venv/bin/python publisher.py --mock-gps --mock-track "Munich Extended Loop"
```

Or run the standalone GPS-only publisher from the root directory:
```bash
python3 mock_gps.py --list-tracks
python3 mock_gps.py --track "Munich Extended Loop"
```

### Run as Linux Systemd Services

Unit templates are provided in `mda-server/mdau_server.service` and `mda-publishers/mdau_pub.service`:

1. Copy both unit files to `/etc/systemd/system/`:
   ```bash
   sudo cp mda-server/mdau_server.service mda-publishers/mdau_pub.service /etc/systemd/system/
   ```
2. Edit `/etc/systemd/system/mdau_server.service` and `/etc/systemd/system/mdau_pub.service` to match your Linux `User`/`Group` and repo path (`WorkingDirectory` is the only path line you need to change in each file; `mdau_server.service` also includes `--graceful-timeout 3` and `TimeoutStopSec=5` so active SSE connections don't stall `systemctl stop`/`restart`).
3. Allow the UI (**Settings → Devices**) to restart services and run `arp-scan --localnet` without a sudo password prompt (`install.sh` also sets this up automatically):
   ```bash
   echo "$USER ALL=(root) NOPASSWD: $(command -v systemctl) restart mdau_pub.service, $(command -v systemctl) restart mdau_server.service, $(command -v arp-scan || echo /usr/sbin/arp-scan) --localnet" | sudo tee /etc/sudoers.d/envbike >/dev/null
   sudo chmod 0440 /etc/sudoers.d/envbike
   sudo visudo -cf /etc/sudoers.d/envbike
   ```
4. Reload systemd, enable on boot, and start both services:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable --now mdau_server.service mdau_pub.service
   ```
5. Check status or logs anytime:
   ```bash
   sudo systemctl status mdau_server.service mdau_pub.service
   journalctl -u mdau_server.service -u mdau_pub.service -f
   ```

### Web UI & Security

- **Tabs**: **Dashboard** (campaigns, Mobile/Static start form, live telemetry), **Viewer** (live rolling or per-campaign stats, dual-axis time-series plot, synced concentration map), **Alerts** (PIN-free concentration alert thresholds & actions), and **Settings** (PIN-locked subtabs: **Map**, **Devices**, **Diagnostics**, and **Security**).
- **4-Digit PIN**: The **Settings** tab (Map, Devices, Diagnostics, Security) is protected by a 4-digit PIN (default `1234`, or set `MDA_ADMIN_PIN`; update anytime in **Settings → Security**), while **Dashboard**, **Viewer**, and **Alerts** remain PIN-free. To reset a forgotten PIN from the local command line, remove `"pin_hash"` from `"security"` in `settings.json` (or delete `settings.json`) and restart the server.
- **Multi-Phone Sync**: Active campaigns, recording pause/resume, and alert settings sync automatically across connected phones via SSE (`/api/live/stream`).

---

## Supported Sensors

- **Envea Gas Analyzers** (Modbus/TCP or serial stream):
  - `AC32e`: `NO`, `NO2`, `NOx` (ppb)
  - `O342e`: `O3` (ppb)
  - `CO12e`: `CO` (ppm)
- **Grimm 11-D** (`Grimm11D`, RS-232 over USB): `PM10`, `PM4`, `PM2.5`, `PM1` (µg/m³)
- **Picarro CRDS** (TCP `:51020`): `CH4`, `CO2` (ppm), `H2O` (%)
- **LI-COR LI-7810** (MQTT `:1883`): `CH4-LI`, `CO2-LI`
- **Wind & GPS**: Lufft UMB serial wind sensor and NMEA GPS receiver (also provides `gps_time` synchronization).

---

## Frontend Build (`mda-server/static/`)

If you edit TypeScript/CSS files in `mda-server/static/src/`, rebuild `mda-server/static/dist/bundle.js`:

```bash
cd mda-server/static
npm install
npm run build
```

---

## Exporting Campaign Data

- **Web Dashboard**: Click **JSON** or **CSV** next to any campaign on `http://127.0.0.1:5000` (streams all gas/PM measurements matched to the nearest GPS fix within 15 seconds).
- **GPS Clock Sync**: Handled automatically by `GpsPublisher` (`sudo -n date -s` + `hwclock -w`) on the first valid GPS fix.
