"""SQLite storage. Every query that takes a value uses a bound parameter (CWE-89)."""
from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

SCHEMA_VERSION = 1


@contextmanager
def connect(path: str) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:  # commits on success, rolls back on error
            yield conn
    finally:
        conn.close()


# Individual DDL statements extracted from SCHEMA so they can be executed inside a
# real transaction (executescript() issues an implicit COMMIT, breaking atomicity).
_DDL = [
    """CREATE TABLE IF NOT EXISTS users (
        id            INTEGER PRIMARY KEY,
        username      TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role          TEXT NOT NULL CHECK (role IN ('user', 'admin'))
    )""",
    """CREATE TABLE IF NOT EXISTS sessions (
        token_hash TEXT PRIMARY KEY,
        user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        csrf_token TEXT NOT NULL,
        expires_at TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS events (
        id             INTEGER PRIMARY KEY,
        occurred_at    TEXT NOT NULL,
        username       TEXT NOT NULL,
        account_exists INTEGER NOT NULL,
        outcome        TEXT NOT NULL CHECK (outcome IN ('success', 'failure', 'blocked')),
        ip             TEXT NOT NULL,
        device_hash    TEXT NOT NULL,
        user_agent     TEXT NOT NULL,
        score          INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
        level          TEXT NOT NULL CHECK (level IN ('Low', 'Medium', 'High')),
        signals        TEXT NOT NULL,
        is_fictional   INTEGER NOT NULL DEFAULT 0,
        scenario       TEXT,
        review         TEXT NOT NULL DEFAULT 'unreviewed'
                       CHECK (review IN ('unreviewed', 'legitimate', 'suspicious'))
    )""",
    "CREATE INDEX IF NOT EXISTS ix_events_user ON events (username, is_fictional, occurred_at)",
    "CREATE INDEX IF NOT EXISTS ix_events_ip ON events (ip, is_fictional, occurred_at)",
]


def init_db(path: str) -> None:
    """Create or migrate the schema. PRAGMA user_version tracks the applied version.

    Uses individual execute() calls instead of executescript() so that all DDL and
    the version stamp are covered by a single atomic transaction (executescript()
    issues an implicit COMMIT before running, which would break rollback on failure).
    """
    with connect(path) as conn:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise RuntimeError("Database was created by a newer LoginGuardian version")
        for stmt in _DDL:
            conn.execute(stmt)
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")  # trusted constant
