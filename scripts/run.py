#!/usr/bin/env python3
"""Start the web app."""
import os

import _common  # noqa: F401
import uvicorn

from loginguardian.api import create_app
from loginguardian.config import Settings


def main() -> None:
    settings = Settings.from_env()
    if not settings.admin_password:
        raise SystemExit("No admin password set. Run: python scripts/setup.py")

    # LG_BEHIND_PROXY=true  — set this on managed platforms (Render, Railway, Fly.io)
    # so that uvicorn trusts X-Forwarded-For / X-Forwarded-Proto from the platform proxy.
    # Leave it unset (default false) for direct / VPS deployments where you own the proxy.
    behind_proxy = os.environ.get("LG_BEHIND_PROXY", "false").lower() == "true"

    # PORT is injected automatically by Render and some other platforms; LG_PORT takes
    # precedence when explicitly set, otherwise fall back to the platform-supplied PORT.
    port = settings.port
    if behind_proxy and "PORT" in os.environ and "LG_PORT" not in os.environ:
        try:
            port = int(os.environ["PORT"])
        except ValueError:
            pass

    uvicorn.run(
        create_app(settings),
        host=settings.host,
        port=port,
        proxy_headers=behind_proxy,
        forwarded_allow_ips="*" if behind_proxy else None,
        server_header=False,
    )


if __name__ == "__main__":
    main()
