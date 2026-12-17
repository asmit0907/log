"""Rule-based risk engine.

Pure functions: no database, no clock, no network. The same input always gives the
same score, which makes every alert explainable and testable.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime

# Points per rule. The total is capped at 100.
REPEATED_FAILURES_POINTS = 25  # 3-4 failures
BURST_FAILURES_POINTS = 40     # 5 or more failures
SUCCESS_AFTER_FAILURES_POINTS = 35
SPRAY_POINTS = 40
NEW_DEVICE_POINTS = 20
NEW_IP_POINTS = 15
UNUSUAL_HOUR_POINTS = 15

FAILURE_THRESHOLD = 3
BURST_THRESHOLD = 5
SPRAY_ACCOUNTS = 4
# Behaviour rules stay silent until there is enough history (cold-start protection).
MIN_BASELINE_FAMILIARITY = 3
MIN_BASELINE_HOURS = 5
HOUR_TOLERANCE = 3
MEDIUM_AT, HIGH_AT = 30, 60


@dataclass(frozen=True)
class Attempt:
    occurred_at: datetime  # timezone-aware UTC
    outcome: str           # success | failure | blocked
    ip: str
    device_hash: str


@dataclass(frozen=True)
class Context:
    """History gathered before the current attempt."""
    recent_failures: int = 0       # for this account, since its last success, in window
    accounts_failed_from_ip: int = 0  # distinct accounts, including the current failure
    baseline: list[Attempt] = field(default_factory=list)  # trusted successful logins


@dataclass(frozen=True)
class Signal:
    code: str
    points: int
    reason: str


@dataclass(frozen=True)
class Assessment:
    score: int
    level: str
    signals: list[Signal]

    def signals_as_dicts(self) -> list[dict]:
        return [asdict(s) for s in self.signals]


def level_for(score: int) -> str:
    if score >= HIGH_AT:
        return "High"
    return "Medium" if score >= MEDIUM_AT else "Low"


def hour_distance(a: int, b: int) -> int:
    """Distance on a 24-hour clock, so 23:00 and 01:00 are two hours apart."""
    diff = abs(a - b) % 24
    return min(diff, 24 - diff)


def assess(attempt: Attempt, ctx: Context) -> Assessment:
    signals: list[Signal] = []
    add = lambda code, points, reason: signals.append(Signal(code, points, reason))  # noqa: E731
    failed = attempt.outcome != "success"
    failures = ctx.recent_failures + (1 if failed else 0)

    if failures >= FAILURE_THRESHOLD:
        points = BURST_FAILURES_POINTS if failures >= BURST_THRESHOLD else REPEATED_FAILURES_POINTS
        add("REPEATED_FAILURES", points,
            f"{failures} failed attempts for this account in a short time")
    if not failed and ctx.recent_failures >= FAILURE_THRESHOLD:
        add("SUCCESS_AFTER_FAILURES", SUCCESS_AFTER_FAILURES_POINTS,
            f"Successful sign-in right after {ctx.recent_failures} failures")
    if failed and ctx.accounts_failed_from_ip >= SPRAY_ACCOUNTS:
        add("PASSWORD_SPRAY", SPRAY_POINTS,
            f"This IP failed against {ctx.accounts_failed_from_ip} different accounts")

    if len(ctx.baseline) >= MIN_BASELINE_FAMILIARITY:
        if attempt.device_hash not in {a.device_hash for a in ctx.baseline}:
            add("NEW_DEVICE", NEW_DEVICE_POINTS, "Device not seen in earlier successful sign-ins")
        if attempt.ip not in {a.ip for a in ctx.baseline}:
            add("NEW_IP", NEW_IP_POINTS, "IP address not seen in earlier successful sign-ins")
    if len(ctx.baseline) >= MIN_BASELINE_HOURS:
        hour = attempt.occurred_at.hour
        nearest = min(hour_distance(hour, a.occurred_at.hour) for a in ctx.baseline)
        if nearest > HOUR_TOLERANCE:
            add("UNUSUAL_HOUR", UNUSUAL_HOUR_POINTS,
                f"{hour:02d}:00 UTC is {nearest} hours from any usual sign-in hour")

    score = min(100, sum(s.points for s in signals))
    return Assessment(score, level_for(score), signals)


def rule_catalogue() -> list[dict]:
    """Describe the rules from the same constants the engine uses, so the UI cannot drift."""
    return [
        {"code": "REPEATED_FAILURES", "title": "Repeated failures",
         "points": [REPEATED_FAILURES_POINTS, BURST_FAILURES_POINTS],
         "when": f"{FAILURE_THRESHOLD} or more failures for one account in the time window "
                 f"(higher points from {BURST_THRESHOLD})."},
        {"code": "SUCCESS_AFTER_FAILURES", "title": "Success after failures",
         "points": [SUCCESS_AFTER_FAILURES_POINTS],
         "when": f"A successful sign-in straight after {FAILURE_THRESHOLD} or more failures."},
        {"code": "PASSWORD_SPRAY", "title": "Password spraying", "points": [SPRAY_POINTS],
         "when": f"One IP address fails against {SPRAY_ACCOUNTS} or more accounts."},
        {"code": "NEW_DEVICE", "title": "Unfamiliar device", "points": [NEW_DEVICE_POINTS],
         "when": f"Device not seen before, once {MIN_BASELINE_FAMILIARITY} trusted sign-ins exist."},
        {"code": "NEW_IP", "title": "Unfamiliar IP address", "points": [NEW_IP_POINTS],
         "when": f"Address not seen before, once {MIN_BASELINE_FAMILIARITY} trusted sign-ins exist."},
        {"code": "UNUSUAL_HOUR", "title": "Unusual hour", "points": [UNUSUAL_HOUR_POINTS],
         "when": f"More than {HOUR_TOLERANCE} hours from every usual hour, once "
                 f"{MIN_BASELINE_HOURS} trusted sign-ins exist."},
    ]
