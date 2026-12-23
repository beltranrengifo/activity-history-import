"""Stay below Strava's 15-minute and daily limits (overall and read-only)."""

from __future__ import annotations

import time
from typing import Callable, Mapping

from .errors import DailyLimitReached

WINDOW_SECONDS = 900  # windows reset at :00, :15, :30 and :45
OVERALL = "X-RateLimit"
READ = "X-ReadRateLimit"


class RateLimiter:
    def __init__(
        self,
        margin: int,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.time,
    ):
        self._margin = margin
        self._sleep = sleep
        self._clock = clock
        self._remaining = {}  # limit name -> (left in window, left today)

    def record(self, headers: Mapping[str, str]) -> None:
        for name in (OVERALL, READ):
            limit, usage = headers.get(f"{name}-Limit"), headers.get(f"{name}-Usage")
            if limit and usage:
                self._remaining[name] = tuple(
                    int(top) - int(used) for top, used in zip(limit.split(","), usage.split(","))
                )

    def before_request(self, is_read: bool) -> None:
        names = [name for name in ((OVERALL, READ) if is_read else (OVERALL,)) if name in self._remaining]
        if any(self._remaining[name][1] <= self._margin for name in names):
            raise DailyLimitReached(
                "Strava daily limit reached (resets at midnight UTC). Run the same command again tomorrow."
            )
        if any(self._remaining[name][0] <= self._margin for name in names):
            self.wait_for_next_window()

    def wait_for_next_window(self) -> None:
        now = self._clock()
        seconds = (now // WINDOW_SECONDS + 1) * WINDOW_SECONDS + 5 - now
        print(f"15-minute limit reached, waiting {int(seconds)}s...", flush=True)
        self._sleep(seconds)
        self._remaining.clear()
