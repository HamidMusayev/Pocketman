"""Tiny in-process sliding-window limiter for the auth endpoints.

Pocketman runs as a single uvicorn process, so an in-memory store is enough;
it resets on restart, which is acceptable for brute-force throttling.
"""

import time
from collections import OrderedDict, deque
from threading import Lock

from fastapi import HTTPException, Request, status


# Most keys kept at once. Past this, keys with no hit inside the longest window
# any caller uses are dropped first, then the least recently used ones; never
# all of them: clearing everything would let someone reset a victim's
# failed-login count by spraying random usernames.
MAX_KEYS = 50_000
LONGEST_WINDOW_SECONDS = 60 * 60


class SlidingWindowLimiter:
    def __init__(self, max_keys: int = MAX_KEYS) -> None:
        self._hits: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = Lock()
        self._max_keys = max_keys

    def _prune(self, key: str, window: float, now: float) -> deque[float]:
        q = self._hits.setdefault(key, deque())
        while q and q[0] <= now - window:
            q.popleft()
        return q

    def check(self, key: str, limit: int, window: float) -> None:
        """Raise 429 if `key` already has `limit` hits inside the window."""
        now = time.monotonic()
        with self._lock:
            q = self._prune(key, window, now)
            if len(q) >= limit:
                retry_after = max(1, int(q[0] + window - now) + 1)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many attempts. Please try again later.",
                    headers={"Retry-After": str(retry_after)},
                )

    def hit(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            self._hits.setdefault(key, deque()).append(now)
            self._hits.move_to_end(key)
            # keep memory bounded if someone sprays random usernames
            if len(self._hits) > self._max_keys:
                stale = [k for k, q in self._hits.items() if not q or q[-1] <= now - LONGEST_WINDOW_SECONDS]
                for k in stale:
                    del self._hits[k]
            while len(self._hits) > self._max_keys:
                self._hits.popitem(last=False)

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)


limiter = SlidingWindowLimiter()


def client_ip(request: Request) -> str:
    """The caller's address, for per-IP limits.

    nginx works out the real client with its realip module (trusting only the
    proxies on the private network, i.e. Coolify's Traefik) and sends it as
    X-Real-IP, overwriting whatever the client sent. X-Forwarded-For is never
    read: its first entry is whatever the client chose to put there, so using
    it would let anyone pick a fresh "IP" for every request."""
    real = (request.headers.get("x-real-ip") or "").strip()
    if real:
        return real
    return request.client.host if request.client else "unknown"
