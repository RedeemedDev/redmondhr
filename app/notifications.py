"""Reminder windows for the dashboard and reports.

Recurring dates (birthdays, raises, milestones) stay overdue for LOOKBACK_DAYS
after they pass, then roll to the next occurrence. License and health card
dates stay overdue until cleared. Orientation and probation only apply when
the company start date is within the last RECENT_HIRE_MONTHS.
"""
from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta
from typing import Any


LOOKBACK_DAYS = 60
RECENT_HIRE_MONTHS = 6
DEFAULT_BOX_WINDOW_DAYS = 30
MIN_WINDOW_DAYS = 1
MAX_WINDOW_DAYS = 365

# Dashboard boxes, in display order. Kinds in a box share one card.
BOXES: list[tuple[str, str, frozenset[str]]] = [
    ("dl_expiry", "Driver's license expiry", frozenset({"dl_expiry"})),
    ("health_card_expiry", "Health card expiry", frozenset({"health_card_expiry"})),
    ("follow_up_orientation", "Follow-Up Orientation", frozenset({"follow_up_orientation"})),
    ("probation_over", "Probation Over", frozenset({"probation_over"})),
    ("birthday", "Birthdays", frozenset({"birthday"})),
    ("raise", "Raises", frozenset({"raise", "raise_missing_promo"})),
    ("milestone", "Milestones", frozenset({"milestone", "milestone_tl"})),
]

REPORT_KINDS = frozenset({"birthday", "raise", "raise_missing_promo", "milestone", "milestone_tl"})

_BOX_KEYS = frozenset(key for key, _, _ in BOXES)


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    value = str(value).strip()
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def add_months(d: date, months: int) -> date:
    """Add calendar months, clamping day to end of target month when needed."""
    year = d.year + (d.month - 1 + months) // 12
    month = (d.month - 1 + months) % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def anniversary_in_year(event: date, year: int) -> date:
    """Month/day of event in year. Feb 29 becomes Feb 28 in non-leap years."""
    try:
        return event.replace(year=year)
    except ValueError:
        return event.replace(year=year, day=28)


def _days_until(target: date, today: date) -> int:
    return (target - today).days


def classify_window(days: int) -> str:
    if days < 0:
        return "overdue"
    if days == 0:
        return "today"
    return "upcoming"


def _years_phrase(years: int, tail: str) -> str:
    unit = "year" if years == 1 else "years"
    return f"{years} {unit} {tail}"


def _annual_dates(base: date, today: date, *, min_years: int, max_years: int | None = None) -> list[date]:
    """Anniversary dates from min_years through a little past today."""
    last = (today.year - base.year) + 2
    if max_years is not None:
        last = min(last, max_years)
    if last < min_years:
        return []
    return [anniversary_in_year(base, base.year + n) for n in range(min_years, last + 1)]


def _step_dates(base: date, today: date, *, step: int, max_years: int | None = None) -> list[date]:
    """Anniversary dates every `step` years, optionally stopping at max_years."""
    last_needed = (today.year - base.year) + step
    n = step
    found: list[date] = []
    while n <= last_needed and (max_years is None or n <= max_years):
        found.append(anniversary_in_year(base, base.year + n))
        n += step
        if n > 400:
            break
    return found


def _pick_occurrence(
    candidates: list[date],
    today: date,
    window_end: date,
    lookback_days: int = LOOKBACK_DAYS,
) -> date | None:
    """Latest past date inside the lookback, otherwise the next date inside the window.

    Only one occurrence is returned so clearing this year's reminder does not
    immediately surface next year's.
    """
    past = [d for d in candidates if d < today]
    if past:
        latest = max(past)
        if (today - latest).days <= lookback_days:
            return latest
    upcoming = [d for d in candidates if today <= d <= window_end]
    if upcoming:
        return min(upcoming)
    return None


def _sort_key(item: dict[str, Any]) -> tuple:
    rank = {"flag": 0, "overdue": 1, "today": 2, "upcoming": 3}.get(item.get("status"), 4)
    days = item.get("days")
    if days is None:
        days = -10**6
    return (rank, days, (item.get("employee_name") or "").lower(), item.get("label") or "")


def _history_rows(emp: dict[str, Any], histories: dict[int, list[dict]] | None) -> list[dict]:
    if histories is not None and emp.get("id") in histories:
        return histories[emp["id"]]
    return list(emp.get("wage_history") or [])


def team_lead_promotion_date(rows: list[dict]) -> date | None:
    """Latest wage-history row recorded as a promotion."""
    found: list[date] = []
    for row in rows:
        if (row.get("event_type") or "") != "promotion":
            continue
        parsed = _parse_date(row.get("effective_date"))
        if parsed:
            found.append(parsed)
    return max(found) if found else None


def _is_team_lead(emp: dict[str, Any]) -> bool:
    return (emp.get("role") or "") == "team_lead"


def _hired_recently(start: date, today: date) -> bool:
    if start > today:
        return False
    return start >= add_months(today, -RECENT_HIRE_MONTHS)


def _make_item(
    emp: dict[str, Any],
    *,
    kind: str,
    label: str,
    event_date: date | str,
    today: date,
    detail: str | None = None,
    status: str | None = None,
    days: int | None = None,
    event_key: str | None = None,
) -> dict[str, Any]:
    if isinstance(event_date, date):
        iso = event_date.isoformat()
        days = _days_until(event_date, today)
        status = classify_window(days)
    else:
        iso = event_date or ""
        status = status or "flag"
    eid = emp["id"]
    item = {
        "employee_id": eid,
        "employee_name": emp.get("name") or "",
        "kind": kind,
        "label": label,
        "event_date": iso,
        "days": days,
        "status": status,
        "detail": detail,
        "event_key": event_key or f"{kind}:{eid}:{iso}",
    }
    item["note"] = employee_note(item)
    return item


def employee_note(item: dict[str, Any]) -> str:
    """Useful detail for under the employee name.

    The box title already names the category, so this is only the extra
    wording that used to sit in the item column.
    """
    kind = item.get("kind") or ""
    detail = (item.get("detail") or "").strip()
    label = (item.get("label") or "").strip()
    if kind == "raise_missing_promo":
        return "Promotion date missing"
    if kind == "milestone":
        return label
    if kind == "milestone_tl":
        if label and detail:
            return f"{label} ({detail})"
        return label or detail
    return detail


def _window_days_for(box_key: str, window_days: int, windows: dict[str, int] | None) -> int:
    if windows is not None and box_key in windows:
        return int(windows[box_key])
    return int(window_days)


def _append_absolute(
    items: list[dict[str, Any]],
    emp: dict[str, Any],
    *,
    field: str,
    label: str,
    kind: str,
    today: date,
    window_end: date,
) -> None:
    due = _parse_date(emp.get(field))
    if due and due <= window_end:
        items.append(_make_item(emp, kind=kind, label=label, event_date=due, today=today))


def _append_recurring(
    items: list[dict[str, Any]],
    emp: dict[str, Any],
    *,
    kind: str,
    label: str,
    when: date | None,
    today: date,
    window_end: date,
    detail: str | None = None,
    detail_for: Any = None,
    label_for: Any = None,
    min_years: int = 1,
    max_years: int | None = None,
    step: int | None = None,
) -> None:
    if when is None:
        return
    if step:
        candidates = _step_dates(when, today, step=step, max_years=max_years)
    else:
        candidates = _annual_dates(when, today, min_years=min_years, max_years=max_years)
    chosen = _pick_occurrence(candidates, today, window_end)
    if chosen is None:
        return
    years = chosen.year - when.year
    item_detail = detail_for(years) if detail_for is not None else detail
    item_label = label_for(years) if label_for is not None else label
    items.append(
        _make_item(
            emp,
            kind=kind,
            label=item_label,
            event_date=chosen,
            today=today,
            detail=item_detail,
        )
    )


def build_notifications(
    employees: list[dict[str, Any]],
    window_days: int = 30,
    today: date | None = None,
    histories: dict[int, list[dict]] | None = None,
    windows: dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    """Build reminder rows for every dashboard category.

    `histories` maps employee id to wage/promotion rows. When it is omitted,
    each employee dict may carry its own `wage_history` list.

    `window_days` is one shared look-ahead (reports use this). `windows`
    overrides it per dashboard box key. Overdue items and the 60 day
    lookback do not depend on either value. A box left out of `windows`
    uses `window_days`.
    """
    today = today or date.today()
    window_end = {
        key: today + timedelta(days=_window_days_for(key, window_days, windows))
        for key, _, _ in BOXES
    }
    items: list[dict[str, Any]] = []

    for emp in employees:
        if emp.get("id") is None:
            continue
        history = _history_rows(emp, histories)
        promo = team_lead_promotion_date(history)
        is_lead = _is_team_lead(emp)
        start = _parse_date(emp.get("company_start_date"))

        _append_absolute(
            items,
            emp,
            field="drivers_license_expiry",
            label="Driver's license expiry",
            kind="dl_expiry",
            today=today,
            window_end=window_end["dl_expiry"],
        )
        _append_absolute(
            items,
            emp,
            field="health_card_expiry",
            label="Health card expiry",
            kind="health_card_expiry",
            today=today,
            window_end=window_end["health_card_expiry"],
        )

        if start and _hired_recently(start, today):
            orientation_due = start + timedelta(days=21)
            if orientation_due <= window_end["follow_up_orientation"]:
                items.append(
                    _make_item(
                        emp,
                        kind="follow_up_orientation",
                        label="Follow-Up Orientation",
                        event_date=orientation_due,
                        today=today,
                        detail="3 weeks after start",
                    )
                )
            probation_due = add_months(start, 3)
            if probation_due <= window_end["probation_over"]:
                items.append(
                    _make_item(
                        emp,
                        kind="probation_over",
                        label="Probation Over",
                        event_date=probation_due,
                        today=today,
                        detail="3 months after start",
                    )
                )

        dob = _parse_date(emp.get("date_of_birth"))
        _append_recurring(
            items,
            emp,
            kind="birthday",
            label="Birthday",
            when=dob,
            today=today,
            window_end=window_end["birthday"],
            min_years=1,
            detail_for=lambda years: f"turning {years}",
        )

        if is_lead and promo is None:
            items.append(
                _make_item(
                    emp,
                    kind="raise_missing_promo",
                    label="Team Lead promotion date missing",
                    event_date="",
                    today=today,
                    status="flag",
                    days=None,
                    event_key=f"raise_missing_promo:{emp['id']}",
                )
            )
        else:
            raise_base = promo if is_lead else start
            raise_tail = "as Team Lead" if is_lead else "since start"
            _append_recurring(
                items,
                emp,
                kind="raise",
                label="Yearly raise",
                when=raise_base,
                today=today,
                window_end=window_end["raise"],
                min_years=1,
                detail_for=lambda years, tail=raise_tail: _years_phrase(years, tail),
            )

        _append_recurring(
            items,
            emp,
            kind="milestone",
            label="Milestone",
            when=start,
            today=today,
            window_end=window_end["milestone"],
            step=5,
            label_for=lambda years: f"{years} years at company",
        )

        if is_lead and promo:
            _append_recurring(
                items,
                emp,
                kind="milestone_tl",
                label="New TL Bracket",
                when=promo,
                today=today,
                window_end=window_end["milestone"],
                step=5,
                max_years=10,
                detail_for=lambda years: f"{years} years as TL",
            )

    items.sort(key=_sort_key)
    return items


def group_notifications(
    items: list[dict[str, Any]],
    windows: dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    """One entry per dashboard box, including boxes with no rows."""
    chosen = windows or {}
    grouped: list[dict[str, Any]] = []
    for key, title, kinds in BOXES:
        rows = [item for item in items if item.get("kind") in kinds]
        rows.sort(key=_sort_key)
        try:
            days = int(chosen[key]) if key in chosen else DEFAULT_BOX_WINDOW_DAYS
        except (TypeError, ValueError):
            days = DEFAULT_BOX_WINDOW_DAYS
        grouped.append(
            {"key": key, "title": title, "rows": rows, "window_days": days}
        )
    return grouped


def filter_by_kind(items: list[dict], kinds: set[str]) -> list[dict]:
    return [i for i in items if i["kind"] in kinds]


def list_dismissed_keys(conn) -> set[str]:
    rows = conn.execute("SELECT event_key FROM dismissed_reminders").fetchall()
    return {r["event_key"] for r in rows}


def dismiss_reminder(conn, event_key: str, employee_id: int, kind: str, event_date: str) -> None:
    conn.execute(
        """
        INSERT OR IGNORE INTO dismissed_reminders (event_key, employee_id, kind, event_date)
        VALUES (?, ?, ?, ?)
        """,
        (event_key, employee_id, kind, event_date),
    )


def filter_dismissed(items: list[dict], dismissed: set[str]) -> list[dict]:
    return [i for i in items if i.get("event_key") not in dismissed]


def clamp_window_days(days: int) -> int:
    """Accept a whole number from 1 to 365. Reject anything else."""
    if isinstance(days, bool) or not isinstance(days, int):
        raise ValueError("window days must be a whole number from 1 to 365")
    if days < MIN_WINDOW_DAYS or days > MAX_WINDOW_DAYS:
        raise ValueError("window days must be a whole number from 1 to 365")
    return days


def list_reminder_windows(conn) -> dict[str, int]:
    """Saved day windows for every box. Missing rows use the 30 day default."""
    rows = conn.execute("SELECT box_key, window_days FROM reminder_windows").fetchall()
    stored: dict[str, int] = {}
    for row in rows:
        try:
            stored[row["box_key"]] = clamp_window_days(int(row["window_days"]))
        except (TypeError, ValueError, KeyError):
            continue
    return {key: stored.get(key, DEFAULT_BOX_WINDOW_DAYS) for key, _, _ in BOXES}


def save_reminder_window(conn, box_key: str, window_days: int) -> int:
    """Store one box's look-ahead. Raises ValueError when the input is invalid."""
    if box_key not in _BOX_KEYS:
        raise ValueError("unknown reminder box")
    days = clamp_window_days(window_days)
    conn.execute(
        """
        INSERT INTO reminder_windows (box_key, window_days)
        VALUES (?, ?)
        ON CONFLICT(box_key) DO UPDATE SET window_days = excluded.window_days
        """,
        (box_key, days),
    )
    return days
