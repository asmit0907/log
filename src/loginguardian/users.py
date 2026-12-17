"""Account creation shared by startup seeding and the CLI."""
from __future__ import annotations

import sqlite3

from .security import DEMO_PREFIX, MIN_PASSWORD_LENGTH, USERNAME_RE, hash_password


def create_user(conn: sqlite3.Connection, username: str, password: str, role: str) -> bool:
    """Return True if created, False if the username already exists."""
    username = username.lower()
    if not USERNAME_RE.fullmatch(username) or username.startswith(DEMO_PREFIX):
        raise ValueError("Username: 3-32 of a-z 0-9 . _ - and not starting with 'demo.'")
    if not MIN_PASSWORD_LENGTH <= len(password) <= 128:
        raise ValueError(f"Password must be {MIN_PASSWORD_LENGTH}-128 characters")
    if role not in ("user", "admin"):
        raise ValueError("Role must be 'user' or 'admin'")
    if conn.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
        return False
    conn.execute("INSERT INTO users (username, password_hash, role) VALUES (?,?,?)",
                 (username, hash_password(password), role))
    return True


def reset_password(conn: sqlite3.Connection, username: str, password: str) -> bool:
    """Set a new password and end every session for the account."""
    if not MIN_PASSWORD_LENGTH <= len(password) <= 128:
        raise ValueError(f"Password must be {MIN_PASSWORD_LENGTH}-128 characters")
    row = conn.execute("SELECT id FROM users WHERE username=?", (username.lower(),)).fetchone()
    if not row:
        return False
    conn.execute("UPDATE users SET password_hash=? WHERE id=?", (hash_password(password), row[0]))
    conn.execute("DELETE FROM sessions WHERE user_id=?", (row[0],))
    return True
