"""Guards for a public endpoint: a per-visitor rate limit and a daily cap on cloud spending.

Counts are kept in this process, so run a single worker and a single replica.
"""
from __future__ import annotations

import ipaddress
import json
import logging
import os
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger("uvicorn.error")


class RateLimiter:
    """Allows each visitor a number of requests per window, e.g. 10 per 60 seconds and 100 per day."""

    def __init__(self, *limits: tuple[int, float], max_visitors: int = 10_000):
        self.limits = limits
        self.max_visitors = max_visitors
        self._window = max(seconds for _, seconds in limits)
        self._hits: dict[str, deque[float]] = {}

    def allow(self, visitor: str) -> bool:
        now = time.monotonic()
        hits = self._hits.pop(visitor, deque())  # re-inserted below, so the dict stays ordered by last request
        while hits and now - hits[0] >= self._window:
            hits.popleft()
        allowed = all(sum(now - t < seconds for t in hits) < count for count, seconds in self.limits)
        if allowed:  # refused requests don't count, so waiting always helps
            hits.append(now)
        self._hits[visitor] = hits
        if len(self._hits) > self.max_visitors:  # keep memory bounded: forget whoever has been quiet the longest
            del self._hits[next(iter(self._hits))]
        return allowed


def visitor_key(ip: str) -> str:
    """Group IPv6 addresses by /64, because one visitor usually controls the whole block."""
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if address.version == 6:
        return str(ipaddress.ip_network((address, 64), strict=False))
    return ip


class DailyBudget:
    """Caps spending per UTC day. The worst case is reserved before a call and corrected once the real cost is known,
    so simultaneous requests can't overshoot. With a file, the total survives restarts.
    """

    def __init__(self, limit_usd: float, file: Path | None = None):
        self.limit = limit_usd
        self.file = file
        self.day = self._today()
        self.spent = 0.0
        if file and file.exists():
            saved = json.loads(file.read_text())
            if saved["day"] == self.day:
                self.spent = saved["spent"]

    def reserve(self, usd: float) -> bool:
        if self._today() != self.day:
            self.day, self.spent = self._today(), 0.0
        if self.spent + usd > self.limit:
            return False
        self._set(self.spent + usd)
        return True

    def settle(self, reserved: float, actual: float) -> None:
        self._set(max(0.0, self.spent - reserved + actual))

    def _set(self, spent: float) -> None:
        self.spent = spent
        if self.file:
            try:
                temp = self.file.with_suffix(".tmp")
                temp.write_text(json.dumps({"day": self.day, "spent": spent}))
                os.replace(temp, self.file)  # atomic, so a crash can't leave half a file
            except OSError as e:
                log.error("Can't save today's spending: %s", e)

    @staticmethod
    def _today() -> str:
        return datetime.now(timezone.utc).date().isoformat()
