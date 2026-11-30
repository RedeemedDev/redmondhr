"""Idle watchdog: grace before the first page, then 15 seconds after the last check-in."""
from __future__ import annotations

import unittest

from app.idle import IdleWatchdog, watch_until_idle


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


class IdleWatchdogTests(unittest.TestCase):
    def test_startup_grace_before_any_page(self):
        clock = Clock()
        watchdog = IdleWatchdog(timeout_seconds=15, startup_grace_seconds=45, clock=clock)
        clock.advance(44)
        self.assertFalse(watchdog.should_stop())
        clock.advance(1)
        self.assertTrue(watchdog.should_stop())

    def test_check_in_uses_timeout_not_grace(self):
        clock = Clock()
        watchdog = IdleWatchdog(timeout_seconds=15, startup_grace_seconds=45, clock=clock)
        clock.advance(5)
        watchdog.touch()
        clock.advance(14)
        self.assertFalse(watchdog.should_stop())
        clock.advance(1)
        self.assertTrue(watchdog.should_stop())

    def test_navigation_and_refresh_reset_the_idle_window(self):
        clock = Clock()
        watchdog = IdleWatchdog(timeout_seconds=15, startup_grace_seconds=45, clock=clock)
        watchdog.touch()
        clock.advance(14)
        watchdog.touch()  # another page, or the same page reloading
        clock.advance(14)
        self.assertFalse(watchdog.should_stop())
        clock.advance(1)
        self.assertTrue(watchdog.should_stop())

    def test_fires_only_once(self):
        clock = Clock()
        watchdog = IdleWatchdog(timeout_seconds=15, startup_grace_seconds=0, clock=clock)
        clock.advance(15)
        self.assertTrue(watchdog.should_stop())
        watchdog.mark_fired()
        clock.advance(30)
        self.assertFalse(watchdog.should_stop())


class IdleLoopTests(unittest.IsolatedAsyncioTestCase):
    async def test_loop_calls_shutdown_once_after_timeout(self):
        clock = Clock()
        watchdog = IdleWatchdog(timeout_seconds=15, startup_grace_seconds=45, clock=clock)
        watchdog.touch()
        calls: list[float] = []

        async def sleep(seconds: float) -> None:
            clock.advance(seconds)

        await watch_until_idle(
            watchdog,
            lambda: calls.append(clock.t),
            interval=5,
            sleep=sleep,
        )
        self.assertEqual(calls, [15.0])
        self.assertFalse(watchdog.should_stop())

    async def test_loop_waits_out_a_midway_check_in(self):
        clock = Clock()
        watchdog = IdleWatchdog(timeout_seconds=15, startup_grace_seconds=45, clock=clock)
        watchdog.touch()
        calls: list[float] = []

        async def sleep(seconds: float) -> None:
            clock.advance(seconds)
            if clock.t == 10:
                watchdog.touch()

        await watch_until_idle(
            watchdog,
            lambda: calls.append(clock.t),
            interval=5,
            sleep=sleep,
        )
        self.assertEqual(calls, [25.0])


if __name__ == "__main__":
    unittest.main()
