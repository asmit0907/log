"""One-line JSON logs. Callers must never pass passwords or tokens."""
from __future__ import annotations

import json
import logging
from datetime import UTC, datetime

log = logging.getLogger("loginguardian")

# Field names that must never appear in a log event.  Any call to event() that
# accidentally includes one of these raises ValueError immediately so the mistake
# is caught at development time rather than silently shipping to a log sink.
_FORBIDDEN_FIELDS = frozenset({"password", "password_hash", "token", "token_hash",
                                "secret", "csrf_token", "key", "credential"})


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "time": datetime.now(UTC).isoformat(timespec="seconds"),
            "level": record.levelname,
            "event": record.getMessage(),
            **getattr(record, "fields", {}),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        # json.dumps escapes newlines, which blocks log injection (CWE-117).
        return json.dumps(payload, default=str)


def setup_logging() -> None:
    if not log.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        log.addHandler(handler)
        log.setLevel(logging.INFO)
        log.propagate = False


def event(name: str, **fields: object) -> None:
    """Emit a structured log event.  Raises ValueError if a forbidden field name
    (password, token, secret, etc.) is accidentally passed — enforces the invariant
    that sensitive material never reaches the log sink.
    """
    bad = _FORBIDDEN_FIELDS & fields.keys()
    if bad:
        raise ValueError(f"Forbidden field(s) in log event {name!r}: {sorted(bad)}")
    log.info(name, extra={"fields": fields})
