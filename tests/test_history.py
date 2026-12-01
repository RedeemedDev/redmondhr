"""Wage history edits, profile wage sync, and the required effective date."""
from __future__ import annotations

import os
import tempfile
import unittest
from datetime import date, timedelta

_TMP = tempfile.mkdtemp(prefix="redmondhr-history-")
os.environ.setdefault("REDMONDHR_DATA_DIR", _TMP)
os.environ.setdefault("REDMONDHR_LOAD_DEMO", "0")
os.environ.setdefault("REDMONDHR_PASSWORD", "")
os.environ.setdefault("REDMONDHR_SECRET_KEY", "test-secret")

from starlette.requests import Request

from app import crud
from app.main import app  # noqa: F401  (registers routers)
from app.notifications import build_notifications
from app.routers.employees import employee_add_history, employee_update_history


def _request(path: str) -> Request:
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": [],
        "client": ("127.0.0.1", 123),
        "server": ("127.0.0.1", 8000),
    }
    return Request(scope)


def _person(**extra) -> int:
    data = {
        "name": "History Tester",
        "role": "mover_year_1",
        "wage": "20",
        "company_start_date": "2020-01-15",
        "date_of_hire": "2020-01-15",
    }
    data.update(extra)
    return crud.create_employee(data)


class HistoryTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_date_saves_nothing(self):
        eid = _person()
        before = crud.list_wage_history(eid)
        response = await employee_add_history(
            _request(f"/employees/{eid}/history"),
            eid,
            event_type="wage",
            effective_date="",
            amount="2550",
            note="should not save",
        )
        self.assertEqual(response.status_code, 400)
        html = response.body.decode()
        self.assertIn("Enter an effective date before adding to history.", html)
        self.assertEqual(len(crud.list_wage_history(eid)), len(before))
        self.assertEqual(crud.get_employee(eid)["wage"], "20.00")

    async def test_add_and_edit_sync_profile_wage_from_the_latest_entry(self):
        eid = _person(wage="2000")
        self.assertEqual(crud.get_employee(eid)["wage"], "20.00")
        created = crud.list_wage_history(eid)
        self.assertEqual(created[0]["event_type"], "starting_wage")
        self.assertEqual(created[0]["amount"], "20.00")

        await employee_add_history(
            _request(f"/employees/{eid}/history"),
            eid,
            event_type="wage",
            effective_date="2024-06-01",
            amount="2550",
            note="raise",
        )
        self.assertEqual(crud.get_employee(eid)["wage"], "25.50")

        await employee_add_history(
            _request(f"/employees/{eid}/history"),
            eid,
            event_type="wage",
            effective_date="2023-01-01",
            amount="30.5",
            note="older",
        )
        self.assertEqual(crud.get_employee(eid)["wage"], "25.50")

        latest = next(
            row for row in crud.list_wage_history(eid) if row["effective_date"] == "2024-06-01"
        )
        older = next(
            row for row in crud.list_wage_history(eid) if row["note"] == "older"
        )
        await employee_update_history(
            _request(f"/employees/{eid}/history/{older['id']}"),
            eid,
            older["id"],
            event_type="wage",
            effective_date="2023-01-01",
            amount="875",
            note="older",
        )
        self.assertEqual(crud.get_employee(eid)["wage"], "25.50")

        saved = await employee_update_history(
            _request(f"/employees/{eid}/history/{latest['id']}"),
            eid,
            latest["id"],
            event_type="starting_wage",
            effective_date="2024-06-01",
            amount="32",
            note="updated",
        )
        self.assertEqual(saved.status_code, 303)
        row = crud.get_wage_history_entry(eid, latest["id"])
        self.assertEqual(row["event_type"], "starting_wage")
        self.assertEqual(row["amount"], "32.00")
        self.assertEqual(row["note"], "updated")
        self.assertEqual(crud.get_employee(eid)["wage"], "32.00")

    async def test_same_date_uses_the_most_recently_added_row(self):
        eid = _person(wage="10")
        await employee_add_history(
            _request(f"/employees/{eid}/history"),
            eid,
            event_type="wage",
            effective_date="2024-01-01",
            amount="15",
            note="first",
        )
        await employee_add_history(
            _request(f"/employees/{eid}/history"),
            eid,
            event_type="promotion",
            effective_date="2024-01-01",
            amount="1800",
            note="second",
        )
        self.assertEqual(crud.get_employee(eid)["wage"], "18.00")

    async def test_edit_without_a_date_does_not_change_the_row(self):
        eid = _person()
        row = crud.list_wage_history(eid)[0]
        response = await employee_update_history(
            _request(f"/employees/{eid}/history/{row['id']}"),
            eid,
            row["id"],
            event_type="promotion",
            effective_date="  ",
            amount="99",
            note="nope",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Enter an effective date before saving this history entry.", response.body.decode())
        again = crud.get_wage_history_entry(eid, row["id"])
        self.assertEqual(again["event_type"], "starting_wage")
        self.assertEqual(again["amount"], "20.00")
        self.assertNotEqual(again["note"], "nope")

    async def test_edited_promotion_date_still_drives_the_team_lead_raise(self):
        today = date(2026, 6, 15)
        start = today + timedelta(days=20)
        promo = today + timedelta(days=4)
        eid = _person(
            name="Lead Tester",
            role="team_lead",
            company_start_date=start.replace(year=start.year - 6).isoformat(),
            date_of_hire=start.replace(year=start.year - 6).isoformat(),
            wage="30",
        )
        await employee_add_history(
            _request(f"/employees/{eid}/history"),
            eid,
            event_type="promotion",
            effective_date=promo.replace(year=promo.year - 2).isoformat(),
            amount="30",
            note="Promoted to Team Lead",
        )
        moved = (promo + timedelta(days=3)).replace(year=(promo + timedelta(days=3)).year - 2)
        row = next(item for item in crud.list_wage_history(eid) if item["event_type"] == "promotion")
        await employee_update_history(
            _request(f"/employees/{eid}/history/{row['id']}"),
            eid,
            row["id"],
            event_type="promotion",
            effective_date=moved.isoformat(),
            amount="30",
            note="Promoted to Team Lead",
        )
        emp = crud.get_employee(eid)
        histories = crud.list_wage_history_map([eid])
        items = build_notifications([emp], window_days=30, today=today, histories=histories)
        raise_item = next(item for item in items if item["kind"] == "raise")
        expected = moved.replace(year=moved.year + 2)
        self.assertEqual(raise_item["event_date"], expected.isoformat())
        self.assertEqual(raise_item["detail"], "2 years as Team Lead")


if __name__ == "__main__":
    unittest.main()
