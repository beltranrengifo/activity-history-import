"""Stay below Strava's 15-minute and daily limits (overall and read-only)."""

from __future__ import annotations

import time
from collections.abc import Mapping
from typing import Callable

from .errors import DailyLimitReached

WINDOW_SECONDS = 900  # windows reset at :00, :15, :30 and :45
OVERALL = "X-RateLimit"
READ = "X-ReadRateLimit"


def _parse_pair(value: str | None) -> tuple[int, int] | None:
    """Parse "15-minute,daily". Strava sometimes sends blank values: treat them as unknown."""
    try:
        window, daily = (value or "").split(",")
        return int(window), int(daily)
    except ValueError:
        return None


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
            limit = _parse_pair(headers.get(f"{name}-Limit"))
            usage = _parse_pair(headers.get(f"{name}-Usage"))
            if limit and usage:
                self._remaining[name] = (limit[0] - usage[0], limit[1] - usage[1])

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
