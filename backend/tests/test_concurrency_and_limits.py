"""
Tests for the multi-customer hardening:
  - CPU-bound work runs off the event loop so one user cannot freeze another
  - authentication endpoints are rate limited
"""

import asyncio
import threading
import time

import pytest


from app.core.legacy_rate_limit import SlidingWindowLimiter, client_key
from app.core.concurrency import run_cpu_bound


# ── CPU offloading ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_cpu_work_runs_off_the_event_loop():
    """The calling thread must not be the one doing the work."""
    main_thread = threading.get_ident()

    def worker():
        return threading.get_ident()

    worker_thread = await run_cpu_bound(worker)
    assert worker_thread != main_thread


@pytest.mark.asyncio
async def test_event_loop_stays_responsive_during_cpu_work():
    """
    Regression for the original defect: training ran inline in an async
    handler, so every other request stalled until it finished.
    """
    ticks = 0

    async def heartbeat():
        nonlocal ticks
        while True:
            ticks += 1
            await asyncio.sleep(0.01)

    beat = asyncio.create_task(heartbeat())
    await run_cpu_bound(time.sleep, 0.3)
    beat.cancel()

    # An inline blocking call would have frozen the loop and left ticks near 0
    assert ticks > 5, f"event loop was starved (only {ticks} ticks)"


@pytest.mark.asyncio
async def test_cpu_work_propagates_exceptions():
    def boom():
        raise ValueError("kaboom")

    with pytest.raises(ValueError, match="kaboom"):
        await run_cpu_bound(boom)


@pytest.mark.asyncio
async def test_cpu_work_accepts_args_and_kwargs():
    def add(a, b, c=0):
        return a + b + c

    assert await run_cpu_bound(add, 1, 2, c=3) == 6


# ── Rate limiting ───────────────────────────────────────────────────────

def test_limiter_blocks_after_budget_exhausted():
    lim = SlidingWindowLimiter(max_attempts=3, window_seconds=60, lockout_seconds=30)
    key = "10.0.0.1|bob@example.com"

    for _ in range(3):
        allowed, _ = lim.check(key)
        assert allowed
        lim.record_failure(key)

    allowed, retry_after = lim.check(key)
    assert not allowed
    assert retry_after > 0


def test_limiter_isolates_keys():
    """One targeted account must not lock out everybody else."""
    lim = SlidingWindowLimiter(max_attempts=2, window_seconds=60, lockout_seconds=30)

    for _ in range(2):
        lim.check("10.0.0.1|bob@example.com")
        lim.record_failure("10.0.0.1|bob@example.com")
    assert not lim.check("10.0.0.1|bob@example.com")[0]

    assert lim.check("10.0.0.1|alice@example.com")[0]
    assert lim.check("10.0.0.2|bob@example.com")[0]


def test_successful_login_clears_the_budget():
    lim = SlidingWindowLimiter(max_attempts=3, window_seconds=60, lockout_seconds=30)
    key = "10.0.0.1|bob@example.com"

    for _ in range(2):
        lim.check(key)
        lim.record_failure(key)

    lim.reset(key)
    for _ in range(3):
        assert lim.check(key)[0]
        lim.record_failure(key)


def test_window_expiry_restores_budget():
    lim = SlidingWindowLimiter(max_attempts=2, window_seconds=1, lockout_seconds=1)
    key = "10.0.0.9|x"

    for _ in range(2):
        lim.check(key)
        lim.record_failure(key)
    assert not lim.check(key)[0]

    time.sleep(1.2)          # lockout elapses
    assert lim.check(key)[0]


def test_limiter_is_thread_safe():
    """Handlers run on worker threads, so the counters must be locked."""
    lim = SlidingWindowLimiter(max_attempts=1000, window_seconds=60, lockout_seconds=60)
    key = "10.0.0.5|load"

    def hammer():
        for _ in range(100):
            lim.check(key)
            lim.record_failure(key)

    threads = [threading.Thread(target=hammer) for _ in range(8)]
    for t in threads: t.start()
    for t in threads: t.join()

    # 800 recorded failures against a 1000 budget: still allowed, no lost updates
    assert len(lim._hits[key]) == 800


def _req(xff: str, peer: str):
    class Req:
        headers = {"x-forwarded-for": xff} if xff else {}
        client = type("C", (), {"host": peer})()
    return Req()


def test_client_key_ignores_forwarded_header_without_trusted_proxy(monkeypatch):
    # M0-05: with no trusted proxy configured, X-Forwarded-For is attacker
    # controlled and must be ignored.
    monkeypatch.delenv("TRUSTED_PROXY_HOPS", raising=False)
    req = _req("203.0.113.7, 10.0.0.1", "10.0.0.1")
    assert client_key(req, "Bob@Example.com") == "10.0.0.1|bob@example.com"


def test_client_key_uses_address_seen_by_trusted_proxy(monkeypatch):
    # One trusted proxy appends the real client address as the right-most entry.
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "1")
    req = _req("6.6.6.6, 203.0.113.7", "10.0.0.1")   # 6.6.6.6 forged by the client
    assert client_key(req) == "203.0.113.7"


def test_spoofed_forwarded_header_cannot_reset_lockout(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "1")
    keys = {client_key(_req(f"198.51.100.{i}, 203.0.113.7", "10.0.0.1"), "bob@example.com")
            for i in range(20)}
    # Rotating the forged left-most entry never yields a fresh limiter key.
    assert keys == {"203.0.113.7|bob@example.com"}


def test_client_key_falls_back_to_peer_address():
    class Req:
        headers: dict = {}
        client = type("C", (), {"host": "192.0.2.5"})()

    assert client_key(Req()) == "192.0.2.5"


def test_cpu_pool_recovers_after_shutdown():
    """A second app lifespan in the same process used to hit
    'cannot schedule new futures after shutdown' on every CPU-bound route."""
    import asyncio
    from app.core.concurrency import run_cpu_bound, shutdown_executor

    assert asyncio.run(run_cpu_bound(sum, [1, 2, 3])) == 6
    shutdown_executor(wait=True)
    assert asyncio.run(run_cpu_bound(sum, [4, 5])) == 9
