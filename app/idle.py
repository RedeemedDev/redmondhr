"""Shut down when the browser has really gone away.

The desktop launcher sets REDMONDHR_EXIT_WHEN_IDLE. A dev run
(`uvicorn --reload`) does not, so this watchdog stays off.

Hidden tabs are not treated as closed. Browsers slow or freeze timers in
background tabs, so a missed heartbeat is not a reason to exit. A page
sends an explicit close signal when it is unloading. If that was the last
open page, a short grace period lets a refresh or a new page cancel the
shutdown.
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
    """Decide when the launcher build should exit.

    Before the first check-in, `startup_grace_seconds` gives the browser time
    to open. After any page has connected, silence does not stop the process,
    even for hours.

    `note_page_closed` is the close signal from a page that is unloading.
    When no pages remain, `close_grace_seconds` must pass with no new
    check-in. A refresh, a move to another page, or another open tab cancels
    that pending shutdown.
    """

    def __init__(
        self,
        *,
        startup_grace_seconds: float = 45.0,
        close_grace_seconds: float = 10.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if close_grace_seconds <= 0:
            raise ValueError("close_grace_seconds must be positive")
        if startup_grace_seconds < 0:
            raise ValueError("startup_grace_seconds must be >= 0")
        self.startup_grace_seconds = float(startup_grace_seconds)
        self.close_grace_seconds = float(close_grace_seconds)
        self._clock = clock
        self._started = clock()
        self._last_seen: float | None = None
        self._pages: dict[str, float] = {}
        self._close_at: float | None = None
        self._fired = False

    @property
    def seen_browser(self) -> bool:
        return self._last_seen is not None

    @property
    def open_pages(self) -> int:
        return len(self._pages)

    def touch(self) -> None:
        """A request arrived. Cancel any pending close from the last page."""
        self._last_seen = self._clock()
        self._close_at = None

    def note_page(self, page_id: str) -> None:
        """Record that this document is open."""
        self.touch()
        if page_id:
            self._pages[page_id] = self._last_seen  # type: ignore[assignment]

    def note_page_closed(self, page_id: str) -> None:
        """This document is unloading.

        Other open pages keep the process up, because a background tab may
        not be able to send another heartbeat. If nothing is left, start the
        short close grace. Do not call touch() here: this request itself
        must not cancel the grace it is starting.
        """
        if page_id:
            self._pages.pop(page_id, None)
        if self._pages:
            self._close_at = None
            return
        now = self._clock()
        if self._last_seen is None:
            self._last_seen = now
        self._close_at = now + self.close_grace_seconds

    def idle_seconds(self) -> float:
        now = self._clock()
        if self._last_seen is None:
            return now - self._started
        return now - self._last_seen

    def should_stop(self) -> bool:
        if self._fired:
            return False
        now = self._clock()
        if self._last_seen is None:
            return (now - self._started) >= self.startup_grace_seconds
        if self._close_at is None:
            return False
        return now >= self._close_at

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
    log.warning("No open browser page. Shutting down.")
    os.kill(os.getpid(), signal.SIGTERM)
