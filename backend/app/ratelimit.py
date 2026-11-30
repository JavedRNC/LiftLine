"""Client IP resolution + in-memory sliding-window limiter.

The in-memory limiter is per-process. The DB-level lockout (User.failed_logins / locked_until)
backs it up when running more than one instance.
"""
import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from .config import get_settings


def client_ip(request: Request) -> str:
    s = get_settings()
    if s.behind_cloudflare:
        cf = request.headers.get("cf-connecting-ip")
        if cf:
            return cf.strip()
    if s.trust_proxy:
        xff = request.headers.get("x-forwarded-for")
        if xff:
            # The proxy APPENDS the real client IP; anything earlier is client-controlled.
            last = xff.split(",")[-1].strip()
            if last:
                return last
    return request.client.host if request.client else "unknown"


class SlidingWindow:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str, window: float, now: float) -> deque[float]:
        q = self._hits[key]
        while q and q[0] <= now - window:
            q.popleft()
        return q

    def count(self, key: str, window: float) -> int:
        with self._lock:
            return len(self._prune(key, window, time.monotonic()))

    def add(self, key: str, window: float) -> int:
        with self._lock:
            now = time.monotonic()
            q = self._prune(key, window, now)
            q.append(now)
            return len(q)

    def clear(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


# Three login tiers
IP_LIMIT, IP_WINDOW = 30, 5 * 60  # all attempts per IP
ACCT_IP_LIMIT, ACCT_IP_WINDOW = 5, 15 * 60  # failures per account+IP
ACCT_LIMIT, ACCT_WINDOW = 25, 15 * 60  # failures per account, any IP

login_limiter = SlidingWindow()
