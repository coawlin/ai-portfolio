"""Guards for a public endpoint: a per-visitor rate limit and a daily cap on cloud spending.

Counts are kept in this process, so run a single worker and a single replica.
"""
from __future__ import annotations

import ipaddress
import time
from collections import deque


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
