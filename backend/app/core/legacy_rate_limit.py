"""
In-process rate limiting for authentication endpoints.

Without this, /api/auth/login accepts unlimited password guesses at network
speed, which is the standard way accounts get taken over.

Scope: this is a per-process limiter. With a single uvicorn worker (the
current deployment) it is authoritative. If the backend is ever scaled to
multiple replicas, move the counters into Redis so the budget is shared -
until then N replicas means N times the allowance.
"""

from __future__ import annotations

import os
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple
from starlette.requests import Request


class SlidingWindowLimiter:
    """Allow `max_attempts` per `window_seconds`, with a lockout on breach."""

    def __init__(self, max_attempts: int, window_seconds: int, lockout_seconds: int):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self.lockout_seconds = lockout_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._locked_until: Dict[str, float] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> Tuple[bool, int]:
        """
        Returns (allowed, retry_after_seconds).

        Call before doing the work. Counting happens here so that a flood of
        requests cannot bypass the limit by never reaching `record_failure`.
        """
        now = time.monotonic()
        with self._lock:
            locked_until = self._locked_until.get(key)
            if locked_until is not None:
                if now < locked_until:
                    return False, int(locked_until - now) + 1
                del self._locked_until[key]
                self._hits.pop(key, None)

            hits = self._hits[key]
            while hits and now - hits[0] > self.window_seconds:
                hits.popleft()

            if len(hits) >= self.max_attempts:
                self._locked_until[key] = now + self.lockout_seconds
                return False, self.lockout_seconds

            return True, 0

    def record_failure(self, key: str) -> None:
        """Only failed attempts count toward the budget."""
        with self._lock:
            self._hits[key].append(time.monotonic())

    def reset(self, key: str) -> None:
        """Clear the budget after a successful authentication."""
        with self._lock:
            self._hits.pop(key, None)
            self._locked_until.pop(key, None)


# 5 failed logins per 5 minutes, then a 15-minute lockout for that key.
login_limiter = SlidingWindowLimiter(
    max_attempts=5, window_seconds=300, lockout_seconds=900
)

# Registration is cheaper to abuse but still worth bounding per source IP.
register_limiter = SlidingWindowLimiter(
    max_attempts=10, window_seconds=3600, lockout_seconds=3600
)


def _trusted_proxy_hops() -> int:
    try:
        return max(0, int(os.getenv("TRUSTED_PROXY_HOPS", "0")))
    except ValueError:
        return 0


def client_ip(request: Request) -> str:
    """
    The client address as seen by the first proxy we control.

    X-Forwarded-For is client-controlled: anything to the left of the entries
    our own proxies appended can be forged. Taking the left-most entry (the old
    behaviour) let an attacker rotate a fake address on every request and never
    hit the lockout. With TRUSTED_PROXY_HOPS=N we take the N-th address from the
    right, i.e. the one our outermost trusted proxy saw. With N=0 (default, no
    proxy) the header is ignored entirely.
    """
    peer = request.client.host if request.client else "unknown"
    hops = _trusted_proxy_hops()
    if hops == 0:
        return peer
    forwarded = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    if len(forwarded) >= hops:
        return str(forwarded[-hops])
    return peer


def client_key(request: Request, identifier: str = "") -> str:
    """
    Build a limiter key from the client IP plus (optionally) the account
    being targeted, so one attacker cannot lock out every user by cycling
    addresses, and one IP cannot brute-force many accounts in parallel.
    """
    ip = client_ip(request)
    return f"{ip}|{identifier.lower()}" if identifier else ip
