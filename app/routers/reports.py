"""Reports: birthdays, yearly raises, and tenure milestones, plus CSV export."""
from __future__ import annotations

import csv
import io
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.templating import Jinja2Templates

from app import crud
from app.config import DEFAULT_WINDOW_DAYS
from app.notifications import build_notifications, filter_by_kind

router = APIRouter(tags=["reports"])
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))

RAISE_KINDS = {"raise", "raise_missing_promo"}
MILESTONE_KINDS = {"milestone", "milestone_tl"}
REPORT_KINDS = {"birthday", *RAISE_KINDS, *MILESTONE_KINDS}


def _report_items(days: int) -> list[dict]:
    employees = crud.list_employees()
    histories = crud.list_wage_history_map([e["id"] for e in employees])
    return build_notifications(employees, window_days=days, histories=histories)


def _filter_report_kind(items: list[dict], kind: str) -> list[dict]:
    if kind == "birthdays":
        return filter_by_kind(items, {"birthday"})
    if kind in ("raises", "anniversaries"):
        return filter_by_kind(items, RAISE_KINDS)
    if kind == "milestones":
        return filter_by_kind(items, MILESTONE_KINDS)
    return filter_by_kind(items, REPORT_KINDS)


@router.get("/reports", response_class=HTMLResponse)
async def reports_page(request: Request, days: int = DEFAULT_WINDOW_DAYS):
    if days < 1:
        days = DEFAULT_WINDOW_DAYS
    if days > 365:
        days = 365
    all_items = _report_items(days)
    return templates.TemplateResponse(
        "reports.html",
        {
            "request": request,
            "birthdays": filter_by_kind(all_items, {"birthday"}),
            "raises": filter_by_kind(all_items, RAISE_KINDS),
            "milestones": filter_by_kind(all_items, MILESTONE_KINDS),
            "window_days": days,
        },
    )


@router.get("/reports/export.csv")
async def reports_csv(days: int = DEFAULT_WINDOW_DAYS, kind: str = "all"):
    if days < 1:
        days = DEFAULT_WINDOW_DAYS
    all_items = _report_items(days)
    items = _filter_report_kind(all_items, kind)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["employee_id", "employee_name", "kind", "label", "event_date", "days", "status", "detail"]
    )
    for i in items:
        writer.writerow(
            [
                i["employee_id"],
                i["employee_name"],
                i["kind"],
                i["label"],
                i["event_date"],
                i["days"],
                i["status"],
                i.get("detail") or "",
            ]
        )
    buf.seek(0)
    filename = f"redmondhr_report_{kind}_{days}d.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
