"""Plain-language next steps for each signal. Advice only: nothing runs automatically."""
from __future__ import annotations

GUIDANCE = {
    "REPEATED_FAILURES": {
        "user": "If these were not your attempts, tell your administrator.",
        "admin": "Check the source IP and contact the account owner. Throttling limits further tries.",
    },
    "SUCCESS_AFTER_FAILURES": {
        "user": "If you did not sign in, ask your administrator to reset your password now.",
        "admin": "Confirm with the owner. If it was not them, run scripts/reset_password.py, "
                 "which also ends their sessions.",
    },
    "PASSWORD_SPRAY": {
        "user": "Use a unique password that you do not use anywhere else.",
        "admin": "Block the source at your firewall or proxy and check which accounts it reached.",
    },
    "NEW_DEVICE": {
        "user": "A new browser, private window or cleared cookies can cause this.",
        "admin": "Ask the owner whether this device is theirs before marking it legitimate.",
    },
    "NEW_IP": {
        "user": "VPNs and mobile networks change your address. Check it was you.",
        "admin": "Weigh this with other signals. An address alone proves little.",
    },
    "UNUSUAL_HOUR": {
        "user": "Check whether you signed in at this time.",
        "admin": "Consider travel or shift work before acting.",
    },
}


def guidance_for(codes: list[str], role: str) -> list[dict]:
    audience = "admin" if role == "admin" else "user"
    return [{"code": c, "action": GUIDANCE[c][audience]} for c in codes if c in GUIDANCE]
