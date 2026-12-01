"""Clearing a reminder persists, and a fetch gets JSON instead of a redirect."""
from __future__ import annotations

import json
import os
import tempfile
import unittest

_TMP = tempfile.mkdtemp(prefix="redmondhr-dismiss-")
os.environ["REDMONDHR_DATA_DIR"] = _TMP
os.environ["REDMONDHR_LOAD_DEMO"] = "0"
os.environ["REDMONDHR_PASSWORD"] = ""
os.environ["REDMONDHR_SECRET_KEY"] = "test-secret"

from starlette.requests import Request

from app import crud
from app.database import db_session
from app.main import dashboard, reminders_dismiss
from app.notifications import build_notifications, filter_dismissed, list_dismissed_keys


def _request(path: str, accept: str = "") -> Request:
    headers = []
    if accept:
        headers.append((b"accept", accept.encode()))
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": headers,
        "client": ("127.0.0.1", 123),
        "server": ("127.0.0.1", 8000),
    }
    return Request(scope)


def _employee() -> int:
    return crud.create_employee(
        {
            "name": "Clear Test",
            "role": "mover_year_1",
            "drivers_license_expiry": "2020-01-15",
            "health_card_expiry": "2020-03-01",
        }
    )


def _items_for(eid: int) -> list[dict]:
    items = [
        item
        for item in build_notifications(crud.list_employees(), window_days=30)
        if item["employee_id"] == eid
    ]
    with db_session() as conn:
        dismissed = list_dismissed_keys(conn)
    return filter_dismissed(items, dismissed)


class DismissTests(unittest.IsolatedAsyncioTestCase):
    async def test_json_clear_persists_and_empty_dashboard_celebrates(self):
        eid = _employee()
        keys = _items_for(eid)
        self.assertGreaterEqual(len(keys), 2)
        first = keys[0]
        response = await reminders_dismiss(
            _request("/reminders/dismiss", "application/json"),
            event_key=first["event_key"],
            employee_id=eid,
            kind=first["kind"],
            event_date=first["event_date"],
            next="/?days=30",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.body), {"ok": True})
        self.assertNotIn(first["event_key"], {item["event_key"] for item in _items_for(eid)})

        page = await dashboard(_request("/"))
        html = page.body.decode()
        self.assertIn("celebrate.js?v=", html)
        self.assertIn("/static/styles.css?v=", html)
        self.assertIn("/static/heartbeat.js?v=", html)
        self.assertNotIn("Look-ahead days", html)
        self.assertIn(">Upcoming<", html)
        self.assertIn('id="sound-toggle"', html)
        self.assertIn("Nothing overdue. Go grab a coffee.", html)
        self.assertIn('role="status" hidden', html)

        for item in keys[1:]:
            gone = await reminders_dismiss(
                _request("/reminders/dismiss", "application/json"),
                event_key=item["event_key"],
                employee_id=eid,
                kind=item["kind"],
                event_date=item["event_date"],
                next="/",
            )
            self.assertEqual(gone.status_code, 200)

        caught = await dashboard(_request("/"))
        caught_html = caught.body.decode()
        self.assertIn("Nothing overdue. Go grab a coffee.", caught_html)
        self.assertNotIn('role="status" hidden', caught_html)
        self.assertIn("Nothing due", caught_html)

    async def test_plain_post_still_redirects(self):
        eid = _employee()
        item = _items_for(eid)[0]
        response = await reminders_dismiss(
            _request("/reminders/dismiss"),
            event_key=item["event_key"],
            employee_id=eid,
            kind=item["kind"],
            event_date=item["event_date"],
            next="/?days=14",
        )
        self.assertEqual(response.status_code, 303)
        self.assertTrue(response.headers["location"].endswith("/?days=14"))


if __name__ == "__main__":
    unittest.main()
