"""RedmondHR — manager-only HR toolkit for Redmond & Associates."""
from __future__ import annotations

import asyncio

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app import crud
from app.auth import AuthMiddleware, password_required, verify_password
from app.config import (
    APP_NAME,
    COMPANY_NAME,
    EXIT_WHEN_IDLE,
    IDLE_CLOSE_GRACE_SECONDS,
    IDLE_STARTUP_GRACE_SECONDS,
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
    list_reminder_windows,
    save_reminder_window,
)
from app.templating import STATIC_DIR, make_templates
from app.routers import employees, reports

app = FastAPI(title=APP_NAME, docs_url=None, redoc_url=None)
app.add_middleware(AuthMiddleware)
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = make_templates()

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
        startup_grace_seconds=IDLE_STARTUP_GRACE_SECONDS,
        close_grace_seconds=IDLE_CLOSE_GRACE_SECONDS,
    )
    app.state.idle_watchdog = watchdog
    app.state.idle_task = asyncio.create_task(
        watch_until_idle(watchdog, request_process_shutdown)
    )


@app.api_route("/heartbeat", methods=["GET", "POST"])
async def heartbeat(request: Request):
    """Check-in from an open page, or a close signal when that page is leaving.

    The middleware already counts this request as activity. A closing post
    then drops that page. If it was the last one, the short close grace
    starts. A later request cancels it.
    """
    watchdog = getattr(request.app.state, "idle_watchdog", None)
    if watchdog is not None and request.method == "POST":
        page_id = ""
        closing = False
        try:
            form = await request.form()
        except Exception:
            form = None
        if form is not None:
            page_id = str(form.get("page_id") or "").strip()[:80]
            closing = str(form.get("closing") or "").strip().lower() in {"1", "true", "yes"}
        if closing and page_id:
            watchdog.note_page_closed(page_id)
        elif page_id:
            watchdog.note_page(page_id)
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


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    employees = crud.list_employees()
    histories = crud.list_wage_history_map([e["id"] for e in employees])
    with db_session() as conn:
        dismissed = list_dismissed_keys(conn)
        windows = list_reminder_windows(conn)
    items = build_notifications(employees, histories=histories, windows=windows)
    items = filter_dismissed(items, dismissed)
    overdue_count = sum(1 for i in items if i["status"] in ("overdue", "flag"))
    soon_count = sum(1 for i in items if i["status"] in ("today", "upcoming"))
    boxes = group_notifications(items, windows)
    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "employee_count": len(employees),
            "overdue_count": overdue_count,
            "soon_count": soon_count,
            "boxes": boxes,
            "all_caught_up": all(not box["rows"] for box in boxes),
            "password_on": password_required(),
            "app_name": APP_NAME,
            "company_name": COMPANY_NAME,
        },
    )


@app.get("/notifications")
async def notifications_redirect():
    """Former notifications page. The dashboard lists the same reminders."""
    return RedirectResponse("/", status_code=307)


@app.post("/reminders/window")
async def reminders_window(
    request: Request,
    box_key: str = Form(...),
    window_days: int = Form(...),
):
    """Save one reminder box's Next days setting, then reload the dashboard."""
    try:
        with db_session() as conn:
            saved = save_reminder_window(conn, box_key, window_days)
    except ValueError:
        message = "Enter a whole number from 1 to 365."
        if "application/json" in request.headers.get("accept", ""):
            return JSONResponse({"ok": False, "error": message}, status_code=400)
        return HTMLResponse(message, status_code=400)
    if "application/json" in request.headers.get("accept", ""):
        return JSONResponse({"ok": True, "box_key": box_key, "window_days": saved})
    return RedirectResponse("/", status_code=303)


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
