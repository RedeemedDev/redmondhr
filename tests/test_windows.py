"""Per-box reminder windows: saved in SQLite, and used by the dashboard."""
from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta

_TMP = tempfile.mkdtemp(prefix="redmondhr-windows-")
os.environ.setdefault("REDMONDHR_DATA_DIR", _TMP)
os.environ.setdefault("REDMONDHR_LOAD_DEMO", "0")
os.environ.setdefault("REDMONDHR_PASSWORD", "")
os.environ.setdefault("REDMONDHR_SECRET_KEY", "test-secret")

from starlette.requests import Request

from app import crud
from app.database import SCHEMA, db_session, migrate_schema
from app.main import dashboard, reminders_window
from app.notifications import (
    DEFAULT_BOX_WINDOW_DAYS,
    list_reminder_windows,
    save_reminder_window,
)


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


class WindowStorageTests(unittest.TestCase):
    def test_existing_database_gains_the_window_table(self):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.execute("CREATE TABLE employees (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
        conn.execute("INSERT INTO employees (name) VALUES ('Kept Person')")
        conn.executescript(SCHEMA)
        migrate_schema(conn)
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        self.assertIn("reminder_windows", tables)
        self.assertEqual(conn.execute("SELECT name FROM employees").fetchone()["name"], "Kept Person")
        windows = list_reminder_windows(conn)
        self.assertEqual(set(windows), {
            "dl_expiry",
            "health_card_expiry",
            "follow_up_orientation",
            "probation_over",
            "birthday",
            "raise",
            "milestone",
        })
        self.assertTrue(all(days == DEFAULT_BOX_WINDOW_DAYS for days in windows.values()))

    def test_save_is_remembered_for_one_box_only(self):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.executescript(SCHEMA)
        migrate_schema(conn)
        self.assertEqual(save_reminder_window(conn, "birthday", 14), 14)
        save_reminder_window(conn, "birthday", 21)
        conn.commit()
        windows = list_reminder_windows(conn)
        self.assertEqual(windows["birthday"], 21)
        self.assertEqual(windows["raise"], 30)
        self.assertEqual(windows["milestone"], 30)

    def test_rejects_out_of_range_and_unknown_boxes(self):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.executescript(SCHEMA)
        for bad in (0, 366, -1, True):
            with self.assertRaises(ValueError):
                save_reminder_window(conn, "birthday", bad)
        with self.assertRaises(ValueError):
            save_reminder_window(conn, "not_a_box", 10)
        self.assertEqual(list_reminder_windows(conn)["birthday"], 30)


class WindowEndpointTests(unittest.IsolatedAsyncioTestCase):
    async def test_dashboard_uses_the_saved_window_for_that_box_only(self):
        today = date.today()
        name = "Windowbox Unique"
        license_on = today + timedelta(days=40)
        birthday_on = today + timedelta(days=12)
        health_on = today - timedelta(days=2)
        crud.create_employee(
            {
                "name": name,
                "role": "mover_year_1",
                "date_of_birth": birthday_on.replace(year=1990).isoformat(),
                "drivers_license_expiry": license_on.isoformat(),
                "health_card_expiry": health_on.isoformat(),
            }
        )

        first = (await dashboard(_request("/"))).body.decode()
        self.assertIn(birthday_on.isoformat(), first)
        self.assertIn(health_on.isoformat(), first)
        self.assertNotIn(license_on.isoformat(), first)
        self.assertIn('id="window-dl_expiry"', first)
        self.assertIn('value="30"', first)
        self.assertNotIn("Look-ahead days", first)
        self.assertIn(">Upcoming<", first)

        saved = await reminders_window(
            _request("/reminders/window"),
            box_key="dl_expiry",
            window_days=60,
        )
        self.assertEqual(saved.status_code, 303)
        self.assertEqual(saved.headers["location"], "/")

        widened = (await dashboard(_request("/"))).body.decode()
        self.assertIn(license_on.isoformat(), widened)
        self.assertIn('id="window-dl_expiry"', widened)
        self.assertIn('value="60"', widened)
        self.assertIn(birthday_on.isoformat(), widened)

        narrowed = await reminders_window(
            _request("/reminders/window", "application/json"),
            box_key="birthday",
            window_days=5,
        )
        self.assertEqual(narrowed.status_code, 200)
        quiet = (await dashboard(_request("/"))).body.decode()
        self.assertNotIn(birthday_on.isoformat(), quiet)
        self.assertIn(license_on.isoformat(), quiet)
        self.assertIn(health_on.isoformat(), quiet)

        with db_session() as conn:
            windows = list_reminder_windows(conn)
        self.assertEqual(windows["dl_expiry"], 60)
        self.assertEqual(windows["birthday"], 5)
        self.assertEqual(windows["raise"], 30)

    async def test_window_post_rejects_bad_values(self):
        missing = await reminders_window(
            _request("/reminders/window"),
            box_key="no-such-box",
            window_days=10,
        )
        self.assertEqual(missing.status_code, 400)
        huge = await reminders_window(
            _request("/reminders/window", "application/json"),
            box_key="birthday",
            window_days=900,
        )
        self.assertEqual(huge.status_code, 400)
        self.assertIn(b"1 to 365", huge.body)


if __name__ == "__main__":
    unittest.main()
