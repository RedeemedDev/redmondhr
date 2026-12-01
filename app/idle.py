"""Shut down when no browser page has checked in.

The desktop launcher sets REDMONDHR_EXIT_WHEN_IDLE. A dev run
(`uvicorn --reload`) does not, so this watchdog stays off.
"""
from __future__ import annotations

import logging
import os
import signal
import time
from collections.abc import Awaitable, Callable
from typing import Any

log = logging.getLogger("redmondhr.idle")


class IdleWatchdog:
    """Track the last browser check-in and decide when the process should exit.

    Before the first check-in, `startup_grace_seconds` gives the browser time
    to open. After that, `timeout_seconds` without a check-in means idle.
    A refresh or a move to another page is just another check-in.
    """

    def __init__(
        self,
        *,
        timeout_seconds: float = 15.0,
        startup_grace_seconds: float = 45.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if startup_grace_seconds < 0:
            raise ValueError("startup_grace_seconds must be >= 0")
        self.timeout_seconds = float(timeout_seconds)
        self.startup_grace_seconds = float(startup_grace_seconds)
        self._clock = clock
        self._started = clock()
        self._last_seen: float | None = None
        self._fired = False

    @property
    def seen_browser(self) -> bool:
        return self._last_seen is not None

    def touch(self) -> None:
        """Record that some open page checked in."""
        self._last_seen = self._clock()

    def idle_seconds(self) -> float:
        now = self._clock()
        if self._last_seen is None:
            return now - self._started
        return now - self._last_seen

    def should_stop(self) -> bool:
        if self._fired:
            return False
        if self._last_seen is None:
            return self.idle_seconds() >= self.startup_grace_seconds
        return self.idle_seconds() >= self.timeout_seconds

    def mark_fired(self) -> None:
        self._fired = True


async def watch_until_idle(
    watchdog: IdleWatchdog,
    on_idle: Callable[[], Any],
    *,
    interval: float = 1.0,
    sleep: Callable[[float], Awaitable[None]] | None = None,
) -> None:
    """Poll until the watchdog says stop, then call on_idle once."""
    import asyncio

    if sleep is None:
        sleep = asyncio.sleep
    while True:
        await sleep(interval)
        if watchdog.should_stop():
            watchdog.mark_fired()
            on_idle()
            return


def request_process_shutdown() -> None:
    """Ask uvicorn to exit cleanly so the launcher's wait returns."""
    log.warning("No browser check-in. Shutting down.")
    os.kill(os.getpid(), signal.SIGTERM)
