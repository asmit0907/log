"""Glue between storage and the risk engine."""
from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime, timedelta

from .risk import Assessment, Attempt, Context, assess

BASELINE_LIMIT = 100
BASELINE_DAYS = 90


def utcnow() -> datetime:
    return datetime.now(UTC)


def iso(moment: datetime) -> str:
    """Fixed-width UTC text, so string comparison in SQL matches time order."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def build_context(conn: sqlite3.Connection, username: str, ip: str, now: datetime,
                  outcome: str, fictional: bool, window_minutes: int) -> Context:
    since = iso(now - timedelta(minutes=window_minutes))
    flag = int(fictional)
    # Real and fictional history never mix: every query filters on is_fictional.
    last_success = conn.execute(
        "SELECT MAX(id) FROM events WHERE username=? AND is_fictional=? AND outcome='success'",
        (username, flag)).fetchone()[0] or 0
    failures = conn.execute(
        "SELECT COUNT(*) FROM events WHERE username=? AND is_fictional=? "
        "AND outcome!='success' AND occurred_at>=? AND id>?",
        (username, flag, since, last_success)).fetchone()[0]
    others = {r[0] for r in conn.execute(
        "SELECT DISTINCT username FROM events WHERE ip=? AND is_fictional=? "
        "AND outcome!='success' AND occurred_at>=?", (ip, flag, since))}
    if outcome != "success":
        others.add(username)
    # High-risk or rejected sign-ins are not learned as "normal" (baseline poisoning),
    # unless an admin has confirmed them as legitimate.
    rows = conn.execute(
        "SELECT occurred_at, ip, device_hash FROM events WHERE username=? AND is_fictional=? "
        "AND outcome='success' AND occurred_at>=? "
        "AND (review='legitimate' OR (review='unreviewed' AND level!='High')) "
        "ORDER BY id DESC LIMIT ?",
        (username, flag, iso(now - timedelta(days=BASELINE_DAYS)), BASELINE_LIMIT)).fetchall()
    baseline = [Attempt(parse_iso(r["occurred_at"]), "success", r["ip"], r["device_hash"])
                for r in rows]
    return Context(failures, len(others), baseline)


def is_throttled(conn: sqlite3.Connection, username: str, ip: str, now: datetime,
                 window_minutes: int, per_account_ip: int, per_ip: int) -> bool:
    """Throttle on (account, IP) and IP, so a stranger cannot lock a user out everywhere."""
    since = iso(now - timedelta(minutes=window_minutes))
    base = ("SELECT COUNT(*) FROM events WHERE is_fictional=0 AND outcome='failure' "
            "AND occurred_at>=? AND ip=?")
    if conn.execute(base, (since, ip)).fetchone()[0] >= per_ip:
        return True
    last = conn.execute(
        "SELECT MAX(id) FROM events WHERE is_fictional=0 AND outcome='success' "
        "AND username=? AND ip=?", (username, ip)).fetchone()[0] or 0
    count = conn.execute(base + " AND username=? AND id>?", (since, ip, username, last))
    return count.fetchone()[0] >= per_account_ip


def record_attempt(conn: sqlite3.Connection, *, username: str, account_exists: bool,
                   outcome: str, ip: str, device_hash: str, user_agent: str,
                   now: datetime, window_minutes: int, fictional: bool = False,
                   scenario: str | None = None) -> tuple[int, Assessment]:
    ctx = build_context(conn, username, ip, now, outcome, fictional, window_minutes)
    result = assess(Attempt(now, outcome, ip, device_hash), ctx)
    cur = conn.execute(
        "INSERT INTO events (occurred_at, username, account_exists, outcome, ip, device_hash, "
        "user_agent, score, level, signals, is_fictional, scenario) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (iso(now), username, int(account_exists), outcome, ip, device_hash, user_agent[:200],
         result.score, result.level, json.dumps(result.signals_as_dicts()),
         int(fictional), scenario))
    return cur.lastrowid, result


def event_to_dict(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["signals"] = json.loads(item["signals"])
    item["is_fictional"] = bool(item["is_fictional"])
    item["device"] = item.pop("device_hash")[:8]
    item.pop("account_exists")
    return item
