#!/usr/bin/env python3
"""Add an account. The password is prompted, never passed on the command line."""
import argparse
import getpass

import _common  # noqa: F401

from loginguardian.config import Settings
from loginguardian.db import connect, init_db
from loginguardian.users import create_user


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("username")
    parser.add_argument("--role", choices=("user", "admin"), default="user")
    args = parser.parse_args()
    settings = Settings.from_env()
    init_db(settings.db_path)
    password = getpass.getpass("Password (12+ characters): ")
    try:
        with connect(settings.db_path) as conn:
            created = create_user(conn, args.username, password, args.role)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    print("Created." if created else "That username already exists.")


if __name__ == "__main__":
    main()
