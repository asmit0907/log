"""Configuration loaded from environment variables and an optional .env file."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load_env_file(path: Path) -> None:
    """Load KEY=VALUE lines. Real environment variables always take precedence."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def _int(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.environ.get(name, str(default))
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(f"{name} must be an integer") from None
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return value


def _bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name, "true" if default else "false").lower()
    if raw not in ("true", "false"):
        raise ValueError(f"{name} must be true or false")
    return raw == "true"


@dataclass(frozen=True)
class Settings:
    db_path: str = "loginguardian.db"
    host: str = "127.0.0.1"
    port: int = 8000
    allowed_hosts: tuple[str, ...] = ("localhost", "127.0.0.1")
    cookie_secure: bool = False
    session_minutes: int = 60
    failure_window_minutes: int = 15
    throttle_account_ip: int = 10
    throttle_ip: int = 30
    demo_enabled: bool = True
    admin_username: str = "admin"
    admin_password: str = ""
    user_username: str = "alice"
    user_password: str = ""

    @classmethod
    def from_env(cls, env_file: Path | None = ROOT / ".env") -> Settings:
        if env_file:
            load_env_file(env_file)
        env = os.environ.get
        hosts = env("LG_ALLOWED_HOSTS", env("RENDER_EXTERNAL_HOSTNAME") or "localhost,127.0.0.1")
        return cls(
            db_path=env("LG_DB_PATH", str(ROOT / "loginguardian.db")),
            host=env("LG_HOST", "127.0.0.1"),
            port=_int("LG_PORT", 8000, 1, 65535),
            allowed_hosts=tuple(h.strip() for h in hosts.split(",") if h.strip()),
            cookie_secure=_bool("LG_COOKIE_SECURE", False),
            session_minutes=_int("LG_SESSION_MINUTES", 60, 5, 1440),
            failure_window_minutes=_int("LG_FAILURE_WINDOW_MINUTES", 15, 1, 1440),
            throttle_account_ip=_int("LG_THROTTLE_ACCOUNT_IP", 10, 6, 1000),
            throttle_ip=_int("LG_THROTTLE_IP", 30, 10, 10000),
            demo_enabled=_bool("LG_DEMO_ENABLED", True),
            admin_username=env("LG_ADMIN_USERNAME", "admin"),
            admin_password=env("LG_ADMIN_PASSWORD", ""),
            user_username=env("LG_USER_USERNAME", "alice"),
            user_password=env("LG_USER_PASSWORD", ""),
        )
