"""HTTP API and static dashboard."""
from __future__ import annotations

import csv
import io
import json
import re
import secrets
import threading
from collections import Counter
from datetime import timedelta
from typing import Literal
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import __version__
from .config import ROOT, Settings
from .db import connect, init_db
from .logging_setup import event, log, setup_logging
from .remediation import guidance_for
from .risk import HIGH_AT, MEDIUM_AT, rule_catalogue
from .scenarios import load_scenarios, run_scenario
from .security import hash_password, new_token, token_hash, verify_password
from .service import event_to_dict, is_throttled, iso, parse_iso, record_attempt, utcnow
from .users import create_user

WEB = ROOT / "web"
SESSION_COOKIE, DEVICE_COOKIE = "lg_session", "lg_device"
MAX_BODY_BYTES = 4096
TOKEN_RE = re.compile(r"[A-Za-z0-9_-]{43}")
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; "
                               "frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Permissions-Policy": "accelerometer=(), camera=(), geolocation=(), microphone=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}


class LoginBody(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    username: str = Field(pattern=r"^[A-Za-z0-9._-]{3,32}$")
    password: str = Field(min_length=1, max_length=128)


class ReviewBody(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    review: Literal["unreviewed", "legitimate", "suspicious"]


def csv_safe(value: object) -> object:
    """Neutralise spreadsheet formula injection (CWE-1236)."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    setup_logging()
    init_db(settings.db_path)
    with connect(settings.db_path) as conn:
        for name, password, role in (
                (settings.admin_username, settings.admin_password, "admin"),
                (settings.user_username, settings.user_password, "user")):
            if password and create_user(conn, name, password, role):
                event("account_seeded", username=name, role=role)
    scenarios = load_scenarios()
    dummy_hash = hash_password(new_token())  # equalises timing for unknown accounts
    login_lock = threading.Lock()            # makes throttle check + record atomic

    app = FastAPI(title="LoginGuardian", version=__version__,
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(settings.allowed_hosts))

    @app.middleware("http")
    async def harden(request: Request, call_next):
        response = None
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            origin = request.headers.get("origin")
            length = request.headers.get("content-length", "0")
            if origin and urlsplit(origin).netloc != request.headers.get("host"):
                response = JSONResponse({"detail": "Cross-origin request rejected"}, 403)
            elif "transfer-encoding" in request.headers:
                response = JSONResponse({"detail": "Content-Length required"}, 411)
            else:
                try:
                    body_size = int(length) if length.isdigit() else -1
                except ValueError:
                    body_size = -1
                if body_size < 0 or body_size > MAX_BODY_BYTES:
                    response = JSONResponse({"detail": "Request body too large"}, 413)
        if response is None:
            response = await call_next(request)
        response.headers.update(HEADERS)
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, exc: RequestValidationError):
        # The default handler echoes the input back, which could include a password.
        errors = [{"field": ".".join(map(str, e["loc"])), "message": e["msg"]}
                  for e in exc.errors()]
        return JSONResponse({"detail": "Invalid request", "errors": errors}, 422)

    @app.exception_handler(Exception)
    async def crashed(_: Request, exc: Exception):
        log.error("unhandled_error", exc_info=exc)
        return JSONResponse({"detail": "Internal error"}, 500, headers=HEADERS)

    def current_user(request: Request) -> dict:
        token = request.cookies.get(SESSION_COOKIE, "")
        with connect(settings.db_path) as conn:
            row = conn.execute(
                "SELECT u.username, u.role, s.csrf_token, s.token_hash FROM sessions s "
                "JOIN users u ON u.id = s.user_id WHERE s.token_hash=? AND s.expires_at>?",
                (token_hash(token), iso(utcnow()))).fetchone()
        if not row:
            raise HTTPException(401, "Sign in required")
        return dict(row)

    def csrf_user(request: Request, user: dict = Depends(current_user)) -> dict:
        sent = request.headers.get("x-csrf-token", "")
        if not secrets.compare_digest(sent.encode(), user["csrf_token"].encode()):
            raise HTTPException(403, "Missing or invalid CSRF token")
        return user

    def admin(user: dict = Depends(current_user)) -> dict:
        if user["role"] != "admin":
            raise HTTPException(403, "Admin only")
        return user

    def admin_write(user: dict = Depends(csrf_user)) -> dict:
        return admin(user)

    @app.get("/healthz")
    def health():
        with connect(settings.db_path) as conn:
            conn.execute("SELECT 1")
        return {"status": "ok", "version": __version__}

    @app.post("/api/login")
    def login(body: LoginBody, request: Request):
        username = body.username.lower()
        ip = request.client.host if request.client else "unknown"
        agent = request.headers.get("user-agent", "")
        device = request.cookies.get(DEVICE_COOKIE, "")
        if not TOKEN_RE.fullmatch(device):
            device = new_token()
        with login_lock, connect(settings.db_path) as conn:
            now = utcnow()
            user = conn.execute("SELECT id, password_hash FROM users WHERE username=?",
                                (username,)).fetchone()
            if is_throttled(conn, username, ip, now, settings.failure_window_minutes,
                            settings.throttle_account_ip, settings.throttle_ip):
                outcome = "blocked"
            else:
                valid = verify_password(body.password,
                                        user["password_hash"] if user else dummy_hash)
                outcome = "success" if user and valid else "failure"
            event_id, risk = record_attempt(
                conn, username=username, account_exists=bool(user), outcome=outcome, ip=ip,
                device_hash=token_hash(device), user_agent=agent, now=now,
                window_minutes=settings.failure_window_minutes)
            session = None
            if outcome == "success":
                session = new_token()
                conn.execute("DELETE FROM sessions WHERE expires_at<=?", (iso(now),))
                conn.execute("INSERT INTO sessions VALUES (?,?,?,?)",
                             (token_hash(session), user["id"], new_token(),
                              iso(now + timedelta(minutes=settings.session_minutes))))
        event("login_attempt", event_id=event_id, username=username, ip=ip,
              outcome=outcome, score=risk.score, level=risk.level,
              signals=[s.code for s in risk.signals])
        # The score is never returned here: it would coach an attacker on evasion.
        if outcome == "blocked":
            response = JSONResponse({"detail": "Too many attempts. Try again later."}, 429)
        elif outcome == "failure":
            response = JSONResponse({"detail": "Invalid username or password"}, 401)
        else:
            response = JSONResponse({"status": "ok"})
            response.set_cookie(SESSION_COOKIE, session, max_age=settings.session_minutes * 60,
                                httponly=True, samesite="strict",
                                secure=settings.cookie_secure)
        response.set_cookie(DEVICE_COOKIE, device, max_age=180 * 86400, httponly=True,
                            samesite="strict", secure=settings.cookie_secure)
        return response

    @app.post("/api/logout")
    def logout(response: Response, user: dict = Depends(csrf_user)):
        with connect(settings.db_path) as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash=?", (user["token_hash"],))
        response.delete_cookie(SESSION_COOKIE)
        return {"status": "ok"}

    @app.get("/api/me")
    def me(user: dict = Depends(current_user)):
        return {"username": user["username"], "role": user["role"],
                "csrf_token": user["csrf_token"],
                "demo_enabled": settings.demo_enabled and user["role"] == "admin"}

    def build_filter(user: dict, scope: str, level: str | None, source: str, q: str,
                     review: str | None = None):
        """WHERE clause from fixed fragments; all values are bound parameters."""
        clauses, args = ["1=1"], []
        if scope == "all":
            if user["role"] != "admin":
                raise HTTPException(403, "Admin only")
        else:
            clauses.append("username=? AND is_fictional=0 AND account_exists=1")
            args.append(user["username"])
        if level:
            clauses.append("level=?")
            args.append(level)
        if review:
            clauses.append("review=?")
            args.append(review)
        if source != "all":
            clauses.append("is_fictional=?")
            args.append(int(source == "fictional"))
        if q:
            clauses.append("(instr(lower(username),?)>0 OR instr(ip,?)>0 "
                           "OR instr(lower(signals),?)>0 OR instr(outcome,?)>0)")
            args += [q.lower()] * 4
        return " AND ".join(clauses), args

    Scope = Query("mine", pattern="^(mine|all)$")
    Level = Query(None, pattern="^(Low|Medium|High)$")
    Source = Query("all", pattern="^(all|real|fictional)$")
    Search = Query("", max_length=64)
    Review = Query(None, pattern="^(unreviewed|legitimate|suspicious)$")

    @app.get("/api/events")
    def events(scope: str = Scope, level: str | None = Level, source: str = Source,
               q: str = Search, limit: int = Query(50, ge=1, le=200),
               offset: int = Query(0, ge=0, le=1_000_000), review: str | None = Review,
               user: dict = Depends(current_user)):
        where, args = build_filter(user, scope, level, source, q, review)
        with connect(settings.db_path) as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM events WHERE {where}",  # nosec B608
                                 args).fetchone()[0]
            rows = conn.execute(
                f"SELECT * FROM events WHERE {where} ORDER BY id DESC LIMIT ? OFFSET ?",  # nosec B608
                [*args, limit, offset]).fetchall()
        return {"total": total, "items": [event_to_dict(r) for r in rows]}

    @app.get("/api/summary")
    def summary(scope: str = Scope, source: str = Source, user: dict = Depends(current_user)):
        where, args = build_filter(user, scope, None, source, "")
        with connect(settings.db_path) as conn:
            levels = dict(conn.execute(
                f"SELECT level, COUNT(*) FROM events WHERE {where} GROUP BY level",  # nosec B608
                args).fetchall())
            outcomes = dict(conn.execute(
                f"SELECT outcome, COUNT(*) FROM events WHERE {where} GROUP BY outcome",  # nosec B608
                args).fetchall())
            days = conn.execute(
                f"SELECT substr(occurred_at,1,10) d, level, COUNT(*) n FROM events "  # nosec B608
                f"WHERE {where} AND occurred_at>=? GROUP BY d, level",  # nosec B608
                [*args, iso(utcnow() - timedelta(days=13))[:10]]).fetchall()
            flagged = conn.execute(
                f"SELECT signals FROM events WHERE {where} AND score>0",  # nosec B608
                args).fetchall()
            open_high = conn.execute(
                f"SELECT COUNT(*) FROM events WHERE {where} AND level='High' "  # nosec B608
                "AND review='unreviewed'", args).fetchone()[0]
        signal_counts = Counter(s["code"] for row in flagged for s in json.loads(row["signals"]))
        timeline = {(utcnow() - timedelta(days=i)).strftime("%Y-%m-%d"):
                    {"Low": 0, "Medium": 0, "High": 0} for i in range(13, -1, -1)}
        for row in days:
            if row["d"] in timeline:
                timeline[row["d"]][row["level"]] = row["n"]
        return {"total": sum(levels.values()), "open_high": open_high,
                "signals": [{"code": c, "count": n} for c, n in signal_counts.most_common()],
                "levels": {k: levels.get(k, 0) for k in ("Low", "Medium", "High")},
                "failed": outcomes.get("failure", 0) + outcomes.get("blocked", 0),
                "timeline": [{"date": d, **c} for d, c in timeline.items()]}

    @app.get("/api/export.csv")
    def export(scope: str = Scope, level: str | None = Level, source: str = Source,
               q: str = Search, review: str | None = Review,
               user: dict = Depends(current_user)):
        where, args = build_filter(user, scope, level, source, q, review)
        with connect(settings.db_path) as conn:
            rows = conn.execute(
                f"SELECT * FROM events WHERE {where} ORDER BY id DESC LIMIT 10000",  # nosec B608
                args).fetchall()
        columns = ["id", "occurred_at", "username", "outcome", "ip", "device", "user_agent",
                   "score", "level", "signals", "is_fictional", "review"]
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(columns)
        for row in rows:
            item = event_to_dict(row)
            item["signals"] = "; ".join(f"{s['code']} (+{s['points']})" for s in item["signals"])
            writer.writerow([csv_safe(item[c]) for c in columns])
        return Response(out.getvalue(), media_type="text/csv", headers={
            "Content-Disposition": "attachment; filename=loginguardian-history.csv"})

    @app.get("/api/rules")
    def rules(_: dict = Depends(current_user)):
        return {"rules": rule_catalogue(), "medium_at": MEDIUM_AT, "high_at": HIGH_AT,
                "window_minutes": settings.failure_window_minutes}

    @app.get("/api/events/{event_id}")
    def event_detail(event_id: int, user: dict = Depends(current_user)):
        if not 0 < event_id < 2**63:
            raise HTTPException(404, "Event not found")
        scope = "all" if user["role"] == "admin" else "mine"
        where, args = build_filter(user, scope, None, "all", "")
        with connect(settings.db_path) as conn:
            row = conn.execute(f"SELECT * FROM events WHERE {where} AND id=?",  # nosec B608
                               [*args, event_id]).fetchone()
            # Same answer for "missing" and "not yours", so ids cannot be probed.
            if not row:
                raise HTTPException(404, "Event not found")
            since = iso(parse_iso(row["occurred_at"]) - timedelta(hours=24))
            related = conn.execute(
                f"SELECT * FROM events WHERE {where} AND username=? AND is_fictional=? "  # nosec B608
                "AND id<? AND occurred_at>=? ORDER BY id DESC LIMIT 8",
                [*args, row["username"], row["is_fictional"], event_id, since]).fetchall()
        item = event_to_dict(row)
        item["guidance"] = guidance_for([s["code"] for s in item["signals"]], user["role"])
        return {"event": item, "related": [event_to_dict(r) for r in related]}

    @app.post("/api/events/{event_id}/review")
    def review(event_id: int, body: ReviewBody, user: dict = Depends(admin_write)):
        if not 0 < event_id < 2**63:
            raise HTTPException(404, "Event not found")
        with connect(settings.db_path) as conn:
            changed = conn.execute("UPDATE events SET review=? WHERE id=?",
                                   (body.review, event_id)).rowcount
        if not changed:
            raise HTTPException(404, "Event not found")
        event("event_reviewed", event_id=event_id, review=body.review, by=user["username"])
        return {"status": "ok"}

    def require_demo() -> None:
        if not settings.demo_enabled:
            raise HTTPException(404, "Demo mode is disabled")

    @app.get("/api/admin/scenarios")
    def list_scenarios(_: dict = Depends(admin)):
        require_demo()
        keys = ("id", "title", "category", "description", "expected")
        return [{k: s[k] for k in keys} for s in scenarios.values()]

    @app.post("/api/admin/scenarios/{scenario_id}")
    def play(scenario_id: str, user: dict = Depends(admin_write)):
        require_demo()
        if scenario_id not in scenarios:
            raise HTTPException(404, "Unknown scenario")
        with login_lock, connect(settings.db_path) as conn:
            results = run_scenario(conn, scenarios[scenario_id], utcnow(),
                                   settings.failure_window_minutes)
        event("scenario_played", scenario=scenario_id, by=user["username"])
        return {"scenario": scenario_id, "fictional": True, "results": results}

    @app.delete("/api/admin/fictional")
    def clear(user: dict = Depends(admin_write)):
        require_demo()
        with connect(settings.db_path) as conn:
            removed = conn.execute("DELETE FROM events WHERE is_fictional=1").rowcount
        event("fictional_cleared", removed=removed, by=user["username"])
        return {"removed": removed}

    @app.get("/")
    def index():
        return FileResponse(WEB / "index.html")

    app.mount("/static", StaticFiles(directory=WEB), name="static")
    return app
