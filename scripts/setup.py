#!/usr/bin/env python3
"""Create .env with strong random passwords. Safe to run twice."""
import os
import secrets

from _common import ROOT


def main() -> None:
    env = ROOT / ".env"
    if env.exists():
        print(f".env already exists, left unchanged: {env}")
        return
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    passwords = {key: secrets.token_urlsafe(15) for key in ("LG_ADMIN_PASSWORD", "LG_USER_PASSWORD")}
    for key, value in passwords.items():
        text = text.replace(f"{key}=\n", f"{key}={value}\n")
    fd = os.open(env, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(text)
    print("Created .env (keep it private, it is gitignored).")
    print(f"  admin / {passwords['LG_ADMIN_PASSWORD']}")
    print(f"  alice / {passwords['LG_USER_PASSWORD']}")


if __name__ == "__main__":
    main()
