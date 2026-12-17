"""Replay clearly fictional sign-in stories through the real risk engine."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from .config import ROOT
from .security import DEMO_PREFIX, token_hash
from .service import record_attempt

DATA_DIR = ROOT / "data"
FILES = ("benign.json", "suspicious.json", "malicious.json")
# RFC 5737 ranges are reserved for documentation and belong to nobody.
DOC_PREFIXES = ("192.0.2.", "198.51.100.", "203.0.113.")


_MAX_DAYS_AGO = 365  # prevents scenarios from reaching into arbitrarily distant history


def load_scenarios(data_dir: Path = DATA_DIR) -> dict[str, dict]:
    found: dict[str, dict] = {}
    for name in FILES:
        for item in json.loads((data_dir / name).read_text(encoding="utf-8")):
            for event in item["events"]:
                if not event["user"].startswith(DEMO_PREFIX):
                    raise ValueError(f"Fictional users must start with '{DEMO_PREFIX}'")
                if not event["ip"].startswith(DOC_PREFIXES):
                    raise ValueError("Fictional events must use documentation IP ranges")
                days_ago = event.get("days_ago", 0)
                if not isinstance(days_ago, int) or not 0 <= days_ago <= _MAX_DAYS_AGO:
                    raise ValueError(
                        f"days_ago must be an integer between 0 and {_MAX_DAYS_AGO}, "
                        f"got {days_ago!r} in scenario '{item.get('id')}'"
                    )
            found[item["id"]] = {**item, "category": name.removesuffix(".json")}
    return found


def run_scenario(conn: sqlite3.Connection, scenario: dict, now: datetime,
                 window_minutes: int) -> list[dict]:
    """Replace any earlier run of this scenario, then score its events in order.

    Times are anchored to yesterday (UTC) so no event is ever in the future.
    """
    conn.execute("DELETE FROM events WHERE is_fictional=1 AND scenario=?", (scenario["id"],))
    anchor = (now - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    results = []
    for event in scenario["events"]:
        hour, minute = map(int, event["time"].split(":"))
        moment = anchor - timedelta(days=event["days_ago"]) + timedelta(hours=hour, minutes=minute)
        event_id, risk = record_attempt(
            conn, username=event["user"], account_exists=True, outcome=event["outcome"],
            ip=event["ip"], device_hash=token_hash(event["device"]),
            user_agent=f"FICTIONAL {event['device']}", now=moment,
            window_minutes=window_minutes, fictional=True, scenario=scenario["id"])
        results.append({"id": event_id, "user": event["user"], "outcome": event["outcome"],
                        "time": moment.strftime("%Y-%m-%d %H:%M UTC"), "score": risk.score,
                        "level": risk.level, "signals": [s.code for s in risk.signals]})
    return results
