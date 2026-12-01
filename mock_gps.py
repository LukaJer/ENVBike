#!/usr/bin/env python3
"""Standalone mock GPS publisher using existing XML routes and system time."""

import argparse
from datetime import datetime
from itertools import cycle
import json
import math
import os
import signal
import sys
import time
import urllib.error
import urllib.request
from xml.etree import ElementTree


EARTH_RADIUS_M = 6_371_000.0
DEFAULT_ROUTE_XML = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "mda-server",
    "tests",
    "mock",
    "mock_location_measurements.xml",
)


def list_xml_tracks(xml_path: str) -> list[str]:
    root = ElementTree.parse(xml_path).getroot()
    return [(trk.findtext("name") or "<unnamed>") for trk in root.findall("trk")]


def load_xml_route(xml_path: str, track_name: str | None = None) -> list[tuple[float, float, float, float]]:
    root = ElementTree.parse(xml_path).getroot()
    if track_name:
        needle = track_name.strip().lower()
        trks = [
            trk for trk in root.findall("trk")
            if needle in (trk.findtext("name") or "").strip().lower()
        ]
        if not trks:
            available = [(trk.findtext("name") or "<unnamed>") for trk in root.findall("trk")]
            raise ValueError(f"Track {track_name!r} not found. Available tracks: {available}")
        trkpts = [pt for trk in trks for pt in trk.findall("trkseg/trkpt")]
    else:
        trkpts = root.findall("trk/trkseg/trkpt")

    points: list[tuple[float, float, float, float]] = []
    for trkpt in trkpts:
        ext = trkpt.find("extensions")
        course_el = ext.find("course") if ext is not None else None
        speed_el = ext.find("speed") if ext is not None else None
        points.append((
            float(trkpt.get("lat")),
            float(trkpt.get("lon")),
            float(course_el.text) if course_el is not None and course_el.text else 0.0,
            float(speed_el.text) if speed_el is not None and speed_el.text else 0.0,
        ))
    if not points:
        raise ValueError(f"No track points found in {xml_path}")
    return points


def step_position(
    center_lat: float,
    center_lon: float,
    elapsed_s: float,
    mode: str,
    speed_mps: float,
    radius_m: float,
) -> tuple[float, float, float, float]:
    """Return (lat, lon, heading_deg, speed_mps) for non-route fallback modes."""
    if mode == "static" or speed_mps <= 0:
        return center_lat, center_lon, 0.0, 0.0

    lat_rad = math.radians(center_lat)
    cos_lat = max(1e-6, math.cos(lat_rad))

    if mode == "walk":
        north_m = speed_mps * elapsed_s
        east_m = 0.0
        heading = 0.0
    else:
        r = max(5.0, radius_m)
        theta = (speed_mps / r) * elapsed_s
        north_m = r * math.cos(theta)
        east_m = r * math.sin(theta)
        heading = (math.degrees(math.atan2(math.cos(theta), -math.sin(theta))) + 360.0) % 360.0

    lat = center_lat + math.degrees(north_m / EARTH_RADIUS_M)
    lon = center_lon + math.degrees(east_m / (EARTH_RADIUS_M * cos_lat))
    return lat, lon, heading, speed_mps


def post_json(url: str, payload: dict, timeout: float = 2.0) -> None:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout):
        pass


def main() -> int:
    parser = argparse.ArgumentParser(description="Mock GPS location publisher")
    parser.add_argument("--url", default="http://127.0.0.1:5000", help="Base server URL (default: http://127.0.0.1:5000)")
    parser.add_argument("--mode", choices=["route", "circle", "walk", "static"], default="route", help="Motion mode (default: route)")
    parser.add_argument("-t", "--track", default=None, help="Optional <trk><name> substring from mock_location_measurements.xml")
    parser.add_argument("--route-xml", default=DEFAULT_ROUTE_XML, help="Path to GPX/XML route file")
    parser.add_argument("--list-tracks", action="store_true", help="List available tracks in the route XML and exit")
    parser.add_argument("--lat", type=float, default=48.1351, help="Center/start latitude for circle/walk/static (default: 48.1351)")
    parser.add_argument("--lon", type=float, default=11.5820, help="Center/start longitude for circle/walk/static (default: 11.5820)")
    parser.add_argument("--speed", type=float, default=4.5, help="Speed in m/s for circle/walk (default: 4.5)")
    parser.add_argument("--radius", type=float, default=150.0, help="Circle radius in meters (default: 150.0)")
    parser.add_argument("--interval", type=float, default=1.0, help="Publish interval in seconds (default: 1.0)")
    args = parser.parse_args()

    if args.list_tracks:
        for name in list_xml_tracks(args.route_xml):
            print(name)
        return 0

    route_iter = None
    if args.mode == "route":
        points = load_xml_route(args.route_xml, track_name=args.track)
        route_iter = cycle(points)
        print(f"[mock_gps] Loaded {len(points)} route points from {args.route_xml}" + (f" (track={args.track!r})" if args.track else ""))

    base_url = args.url.rstrip("/")
    loc_url = f"{base_url}/measurement/location"
    log_url = f"{base_url}/measurement/log"

    running = True

    def _stop(_sig, _frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    print(f"[mock_gps] Posting {args.mode} GPS (system time) to {loc_url} every {args.interval}s")

    start_mono = time.monotonic()
    last_log_status = None

    while running:
        tick_start = time.monotonic()
        if route_iter is not None:
            lat, lon, heading, speed = next(route_iter)
        else:
            lat, lon, heading, speed = step_position(
                args.lat, args.lon, tick_start - start_mono, args.mode, args.speed, args.radius
            )
        now = datetime.now()
        payload = {
            "datetime": str(now),
            "latitude": lat,
            "longitude": lon,
            "accuracy": 2.5,
            "heading": heading,
            "speed": speed,
        }
        try:
            post_json(loc_url, payload)
            if last_log_status != "Connected (mock)":
                post_json(log_url, {"datetime": str(now), "sensor": "GPS", "description": "Connected (mock)"})
                last_log_status = "Connected (mock)"
        except urllib.error.URLError as e:
            print(f"[mock_gps] Server unreachable ({e.reason})", file=sys.stderr)
            last_log_status = None
        except Exception as e:
            print(f"[mock_gps] Error: {e}", file=sys.stderr)
            last_log_status = None

        sleep_for = max(0.0, args.interval - (time.monotonic() - tick_start))
        if sleep_for > 0 and running:
            time.sleep(sleep_for)

    try:
        post_json(log_url, {"datetime": str(datetime.now()), "sensor": "GPS", "description": "Disconnected"}, timeout=1.0)
    except Exception:
        pass
    print("[mock_gps] Stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
