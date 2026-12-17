#!/usr/bin/env python3
"""Trigger demo activity.

  python scripts/demo_simulator.py                 all fictional scenarios (server running)
  python scripts/demo_simulator.py brute_force     one scenario
  python scripts/demo_simulator.py --live          real wrong-password attempts on the demo user
  python scripts/demo_simulator.py --offline       no server or network needed (backup plan)
"""
import argparse
import json
import secrets
import sys
import tempfile
import urllib.error
import urllib.request
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.parse import urlsplit

import _common  # noqa: F401

from loginguardian.config import Settings
from loginguardian.db import connect, init_db
from loginguardian.scenarios import load_scenarios, run_scenario
from loginguardian.service import utcnow

COLOURS = {"Low": "\033[32m", "Medium": "\033[33m", "High": "\033[31m"}


def client():
    """An opener with its own cookie jar; ignores system proxies for loopback traffic."""
    return urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                       urllib.request.HTTPCookieProcessor(CookieJar()))


def call(opener, base, path, body=None, csrf=None, method=None):
    headers = {"Content-Type": "application/json", "User-Agent": "lg-simulator"}
    if csrf:
        headers["X-CSRF-Token"] = csrf
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    try:
        with opener.open(request, timeout=30) as response:  # nosec B310
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, {}


def show(scenario, results):
    print(f"\n[FICTIONAL] {scenario['title']}  (expected {scenario['expected']})")
    if len(results) > 8:
        print(f"  ... {len(results) - 8} earlier events not shown")
    for r in results[-8:]:
        colour = COLOURS[r["level"]] if sys.stdout.isatty() else ""
        reset = "\033[0m" if colour else ""
        print(f"  {r['time']}  {r['user']:<12} {r['outcome']:<8} "
              f"{colour}{r['level']:<6} {r['score']:>3}{reset}  {', '.join(r['signals']) or '-'}")


def login(opener, base, username, password):
    status, _ = call(opener, base, "/api/login", {"username": username, "password": password})
    return status


def main() -> None:
    settings = Settings.from_env()
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("scenario", nargs="?", help="scenario id (default: all)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--offline", action="store_true")
    parser.add_argument("--url", default=f"http://127.0.0.1:{settings.port}")
    args = parser.parse_args()
    scenarios = load_scenarios()
    if args.scenario and args.scenario not in scenarios:
        raise SystemExit(f"Unknown scenario. Choose from: {', '.join(scenarios)}")
    chosen = [scenarios[args.scenario]] if args.scenario else list(scenarios.values())

    if args.offline:
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "offline.db")
            init_db(path)
            for scenario in chosen:
                with connect(path) as conn:
                    show(scenario, run_scenario(conn, scenario, utcnow(),
                                                settings.failure_window_minutes))
        return

    # Safety (covers the nosec above): this tool only ever talks to a LoginGuardian on this machine.
    if urlsplit(args.url).hostname not in ("127.0.0.1", "localhost"):
        raise SystemExit("Refusing to run against a non-local address.")
    try:
        if args.live:
            if not settings.user_password:
                raise SystemExit("LG_USER_PASSWORD is not set. Run: python scripts/setup.py")
            opener, user = client(), settings.user_username
            print(f"Sending 5 wrong passwords, then the right one, for '{user}'...")
            for number in range(1, 6):
                status = login(opener, args.url, user, secrets.token_urlsafe(12))
                print(f"  wrong password #{number}: HTTP {status}")
            status = login(opener, args.url, user, settings.user_password)
            print(f"  correct password:  HTTP {status}")
            if status != 200:
                raise SystemExit("Sign-in failed (throttled or password changed). See docs/SETUP.md.")
            print("Done. Refresh the dashboard: the newest event should be High risk.")
            return
        opener = client()
        if login(opener, args.url, settings.admin_username, settings.admin_password) != 200:
            raise SystemExit("Admin sign-in failed. Check .env and docs/SETUP.md.")
        _, me = call(opener, args.url, "/api/me")
        for scenario in chosen:
            status, data = call(opener, args.url, f"/api/admin/scenarios/{scenario['id']}",
                                csrf=me["csrf_token"], method="POST")
            if status != 200:
                raise SystemExit(f"Server returned HTTP {status}. Is LG_DEMO_ENABLED=true?")
            show(scenario, data["results"])
        call(opener, args.url, "/api/logout", csrf=me["csrf_token"], method="POST")
    except urllib.error.URLError:
        raise SystemExit("Cannot reach the server. Start it (python scripts/run.py) "
                         "or use --offline.") from None


if __name__ == "__main__":
    main()
