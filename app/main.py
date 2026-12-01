"""RedmondHR — manager-only HR toolkit for Redmond & Associates."""
from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from app import crud
from app.auth import AuthMiddleware, password_required, verify_password
from app.config import (
    APP_NAME,
    COMPANY_NAME,
    DEFAULT_WINDOW_DAYS,
    EXIT_WHEN_IDLE,
    IDLE_STARTUP_GRACE_SECONDS,
    IDLE_TIMEOUT_SECONDS,
    LOAD_DEMO_ON_FIRST_RUN,
    SECRET_KEY,
    ensure_data_dirs,
)
from app.idle import IdleWatchdog, request_process_shutdown, watch_until_idle
from app.database import init_db, db_session
from app.demo_data import load_demo_data
from app.notifications import (
    build_notifications,
    dismiss_reminder,
    filter_dismissed,
    group_notifications,
    list_dismissed_keys,
)
from app.routers import employees, reports

BASE = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE / "templates"
STATIC_DIR = BASE / "static"

app = FastAPI(title=APP_NAME, docs_url=None, redoc_url=None)
app.add_middleware(AuthMiddleware)
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

app.include_router(employees.router)
app.include_router(reports.router)


@app.middleware("http")
async def note_browser_activity(request: Request, call_next):
    """Any request from an open page counts as a check-in when idle shutdown is armed."""
    watchdog = getattr(request.app.state, "idle_watchdog", None)
    if watchdog is not None:
        watchdog.touch()
    return await call_next(request)


@app.on_event("startup")
def on_startup() -> None:
    ensure_data_dirs()
    init_db()
    if LOAD_DEMO_ON_FIRST_RUN and crud.employee_count() == 0:
        load_demo_data()


@app.on_event("startup")
async def arm_idle_watchdog() -> None:
    if not EXIT_WHEN_IDLE:
        return
    watchdog = IdleWatchdog(
        timeout_seconds=IDLE_TIMEOUT_SECONDS,
        startup_grace_seconds=IDLE_STARTUP_GRACE_SECONDS,
    )
    app.state.idle_watchdog = watchdog
    app.state.idle_task = asyncio.create_task(
        watch_until_idle(watchdog, request_process_shutdown)
    )


@app.api_route("/heartbeat", methods=["GET", "POST"])
async def heartbeat():
    """Lightweight check-in from every open page. Body is empty on purpose."""
    return Response(status_code=204)


@app.get("/health")
async def health():
    return {"status": "ok", "app": APP_NAME}


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, error: str = ""):
    if not password_required():
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse(
        "login.html",
        {"request": request, "error": error, "app_name": APP_NAME},
    )


@app.post("/login")
async def login_submit(request: Request, password: str = Form("")):
    if verify_password(password):
        request.session["authenticated"] = True
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse(
        "login.html",
        {
            "request": request,
            "error": "Incorrect password.",
            "app_name": APP_NAME,
        },
        status_code=401,
    )


@app.get("/logout")
async def logout(request: Request):
    request.session.clear()
    if password_required():
        return RedirectResponse("/login", status_code=303)
    return RedirectResponse("/", status_code=303)


def _window_days(days: int) -> int:
    """Same look-ahead rules as Reports: below 1 uses the default, above 365 caps."""
    if days < 1:
        days = DEFAULT_WINDOW_DAYS
    if days > 365:
        days = 365
    return days


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request, days: int = DEFAULT_WINDOW_DAYS):
    days = _window_days(days)
    employees = crud.list_employees()
    histories = crud.list_wage_history_map([e["id"] for e in employees])
    items = build_notifications(employees, window_days=days, histories=histories)
    with db_session() as conn:
        dismissed = list_dismissed_keys(conn)
    items = filter_dismissed(items, dismissed)
    overdue_count = sum(1 for i in items if i["status"] in ("overdue", "flag"))
    soon_count = sum(1 for i in items if i["status"] in ("today", "upcoming"))
    boxes = group_notifications(items)
    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "employee_count": len(employees),
            "overdue_count": overdue_count,
            "soon_count": soon_count,
            "boxes": boxes,
            "all_caught_up": all(not box["rows"] for box in boxes),
            "window_days": days,
            "password_on": password_required(),
            "app_name": APP_NAME,
            "company_name": COMPANY_NAME,
        },
    )


@app.get("/notifications")
async def notifications_redirect(days: int | None = None):
    """Former notifications page. The dashboard lists the same reminders."""
    if days is None:
        return RedirectResponse("/", status_code=307)
    return RedirectResponse(f"/?days={days}", status_code=307)


@app.post("/reminders/dismiss")
async def reminders_dismiss(
    request: Request,
    event_key: str = Form(...),
    employee_id: int = Form(...),
    kind: str = Form(...),
    event_date: str = Form(...),
    next: str = Form("/"),
):
    with db_session() as conn:
        dismiss_reminder(conn, event_key, employee_id, kind, event_date)
    # Fetch from the dashboard script asks for JSON and animates in place.
    # A normal form POST still redirects so the page works with JavaScript off.
    if "application/json" in request.headers.get("accept", ""):
        return JSONResponse({"ok": True})
    return RedirectResponse(next, status_code=303)
