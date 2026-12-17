#!/usr/bin/env python3
"""Reset an account's password and sign it out everywhere."""
import argparse
import getpass

import _common  # noqa: F401

from loginguardian.config import Settings
from loginguardian.db import connect, init_db
from loginguardian.users import reset_password


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("username")
    args = parser.parse_args()
    settings = Settings.from_env()
    init_db(settings.db_path)
    password = getpass.getpass("New password (12+ characters): ")
    try:
        with connect(settings.db_path) as conn:
            done = reset_password(conn, args.username, password)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    print("Password reset and sessions ended." if done else "No such account.")


if __name__ == "__main__":
    main()
