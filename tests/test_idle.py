"""Idle watchdog: wait for the browser, then stop only after the last page closes."""
from __future__ import annotations

import os
import tempfile
import unittest

os.environ.setdefault("REDMONDHR_DATA_DIR", tempfile.mkdtemp(prefix="redmondhr-idle-"))
os.environ.setdefault("REDMONDHR_LOAD_DEMO", "0")
os.environ.setdefault("REDMONDHR_PASSWORD", "")
os.environ.setdefault("REDMONDHR_EXIT_WHEN_IDLE", "")

from app.idle import IdleWatchdog, watch_until_idle


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


def watchdog(clock: Clock, close_grace: float = 10) -> IdleWatchdog:
    return IdleWatchdog(
        startup_grace_seconds=45,
        close_grace_seconds=close_grace,
        clock=clock,
    )


class IdleWatchdogTests(unittest.TestCase):
    def test_startup_grace_before_any_page(self):
        clock = Clock()
        guard = watchdog(clock)
        clock.advance(44)
        self.assertFalse(guard.should_stop())
        clock.advance(1)
        self.assertTrue(guard.should_stop())

    def test_open_page_survives_hours_without_a_timer(self):
        clock = Clock()
        guard = watchdog(clock)
        guard.note_page("dashboard")
        clock.advance(60 * 60 * 8)
        self.assertFalse(guard.should_stop())
        self.assertEqual(guard.open_pages, 1)

    def test_last_page_close_waits_out_the_grace_period(self):
        clock = Clock()
        guard = watchdog(clock, close_grace=10)
        guard.note_page("dashboard")
        guard.note_page_closed("dashboard")
        clock.advance(9)
        self.assertFalse(guard.should_stop())
        clock.advance(1)
        self.assertTrue(guard.should_stop())

    def test_refresh_or_navigation_cancels_the_close(self):
        clock = Clock()
        guard = watchdog(clock, close_grace=10)
        guard.note_page("dashboard")
        guard.note_page_closed("dashboard")
        clock.advance(4)
        guard.touch()  # the next document request
        guard.note_page("dashboard-reloaded")
        clock.advance(30)
        self.assertFalse(guard.should_stop())

    def test_one_open_tab_keeps_the_app_up_when_another_closes(self):
        clock = Clock()
        guard = watchdog(clock, close_grace=10)
        guard.note_page("dashboard")
        guard.note_page("employees")
        guard.note_page_closed("dashboard")
        clock.advance(60 * 60)
        self.assertFalse(guard.should_stop())
        self.assertEqual(guard.open_pages, 1)
        guard.note_page_closed("employees")
        clock.advance(9)
        self.assertFalse(guard.should_stop())
        clock.advance(1)
        self.assertTrue(guard.should_stop())

    def test_fires_only_once(self):
        clock = Clock()
        guard = IdleWatchdog(startup_grace_seconds=0, close_grace_seconds=10, clock=clock)
        clock.advance(10)
        self.assertTrue(guard.should_stop())
        guard.mark_fired()
        clock.advance(30)
        self.assertFalse(guard.should_stop())


class IdleLoopTests(unittest.IsolatedAsyncioTestCase):
    async def test_loop_shuts_down_once_after_close_grace(self):
        clock = Clock()
        guard = watchdog(clock, close_grace=10)
        guard.note_page("dashboard")
        calls: list[float] = []

        async def sleep(seconds: float) -> None:
            clock.advance(seconds)
            if clock.t == 5:
                guard.note_page_closed("dashboard")

        await watch_until_idle(
            guard,
            lambda: calls.append(clock.t),
            interval=5,
            sleep=sleep,
        )
        # Closed at t=5, grace ends at t=15.
        self.assertEqual(calls, [15.0])
        self.assertFalse(guard.should_stop())

    async def test_loop_ignores_a_close_that_a_new_page_cancels(self):
        clock = Clock()
        guard = watchdog(clock, close_grace=10)
        guard.note_page("dashboard")
        calls: list[float] = []

        async def sleep(seconds: float) -> None:
            clock.advance(seconds)
            if clock.t == 5:
                guard.note_page_closed("dashboard")
            if clock.t == 10:
                guard.note_page("employees")
            if clock.t == 20:
                guard.note_page_closed("employees")

        await watch_until_idle(
            guard,
            lambda: calls.append(clock.t),
            interval=5,
            sleep=sleep,
        )
        # First close would have fired at 15, but the new page cancelled it.
        # Second close at 20 fires at 30.
        self.assertEqual(calls, [30.0])


class HeartbeatRequestTests(unittest.IsolatedAsyncioTestCase):
    async def test_post_close_and_a_new_page_round_trip(self):
        from urllib.parse import urlencode

        from starlette.requests import Request

        from app.main import app, heartbeat

        clock = Clock()
        guard = watchdog(clock, close_grace=10)
        app.state.idle_watchdog = guard

        def make_request(data: dict) -> Request:
            body = urlencode(data).encode()
            sent = False

            async def receive():
                nonlocal sent
                if sent:
                    return {"type": "http.request", "body": b"", "more_body": False}
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}

            scope = {
                "type": "http",
                "http_version": "1.1",
                "method": "POST",
                "scheme": "http",
                "path": "/heartbeat",
                "raw_path": b"/heartbeat",
                "query_string": b"",
                "headers": [(b"content-type", b"application/x-www-form-urlencoded")],
                "client": ("127.0.0.1", 123),
                "server": ("127.0.0.1", 8000),
                "app": app,
            }
            return Request(scope, receive)

        async def post(data: dict):
            # Middleware records the request, then the route reads the form.
            guard.touch()
            response = await heartbeat(make_request(data))
            self.assertEqual(response.status_code, 204)

        try:
            await post({"page_id": "tab-a"})
            self.assertTrue(guard.seen_browser)
            clock.advance(60 * 60 * 5)
            self.assertFalse(guard.should_stop())

            await post({"page_id": "tab-b"})
            await post({"page_id": "tab-a", "closing": "1"})
            clock.advance(30)
            self.assertFalse(guard.should_stop())
            self.assertEqual(guard.open_pages, 1)

            await post({"page_id": "tab-b", "closing": "1"})
            clock.advance(9)
            self.assertFalse(guard.should_stop())
            clock.advance(1)
            self.assertTrue(guard.should_stop())
        finally:
            app.state.idle_watchdog = None


if __name__ == "__main__":
    unittest.main()
