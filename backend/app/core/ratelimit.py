"""
Rate limits shared across replicas (M2-10): a Redis sliding window per key.

Falls back to an in-process window (with a warning) when Redis is down, so a
Redis outage degrades limits to per-replica instead of disabling them.
Responses carry RateLimit-Limit / -Remaining / -Reset; 429 adds Retry-After.
"""

from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from typing import Any

from fastapi import Request, Response

from app.config import get_settings
from app.core.logging import get_logger
from app.core.problems import Problem

logger = get_logger(__name__)

_memory: dict[str, deque[float]] = defaultdict(deque)
_redis = None
_redis_failed_at = 0.0


async def _client() -> Any:
    global _redis, _redis_failed_at
    if _redis is None and time.monotonic() - _redis_failed_at > 30:
        try:
            import redis.asyncio as aioredis

            client = aioredis.from_url(get_settings().REDIS_URL, socket_timeout=0.5, socket_connect_timeout=0.5)
            await client.ping()
            _redis = client
        except Exception:
            _redis_failed_at = time.monotonic()
            logger.warning("ratelimit_redis_unavailable_using_memory")
    return _redis


async def hit(key: str, limit: int, window_s: int) -> tuple[int, int]:
    """Record one request; return (count_in_window, seconds_until_reset)."""
    global _redis
    now = time.time()
    client = await _client()
    if client is not None:
        rkey = f"rl:{key}"
        try:
            pipe = client.pipeline()
            pipe.zremrangebyscore(rkey, 0, now - window_s)
            pipe.zadd(rkey, {f"{now}:{uuid.uuid4().hex}": now})
            pipe.zcard(rkey)
            pipe.zrange(rkey, 0, 0, withscores=True)
            pipe.expire(rkey, window_s + 1)
            _, _, count, oldest, _ = await pipe.execute()
            reset = int(window_s - (now - oldest[0][1])) + 1 if oldest else window_s
            return int(count), max(reset, 1)
        except Exception:
            _redis = None
            logger.warning("ratelimit_redis_error_using_memory")
    q = _memory[key]
    while q and q[0] <= now - window_s:
        q.popleft()
    q.append(now)
    reset = int(window_s - (now - q[0])) + 1
    return len(q), max(reset, 1)


async def enforce(response: Response, key: str, limit: int, window_s: int) -> None:
    count, reset = await hit(key, limit, window_s)
    remaining = max(limit - count, 0)
    headers = {"RateLimit-Limit": str(limit), "RateLimit-Remaining": str(remaining), "RateLimit-Reset": str(reset)}
    if count > limit:
        raise Problem(429, "rate.limited", "Too many requests. Try again later.",
                      headers={**headers, "Retry-After": str(reset)})
    for k, v in headers.items():
        response.headers[k] = v


def client_ip(request: Request) -> str:
    """Socket address unless TRUSTED_PROXY_HOPS says how many proxies to trust."""
    from app.core.legacy_rate_limit import client_ip as _trusted_client_ip

    return str(_trusted_client_ip(request))


def limit_by_ip(name: str, limit: int, window_s: int):  # type: ignore[no-untyped-def]
    async def dependency(request: Request, response: Response) -> None:
        await enforce(response, f"{name}:ip:{client_ip(request)}", limit, window_s)
    return dependency


async def reset() -> None:
    """Clear every window (tests)."""
    _memory.clear()
    client = await _client()
    if client is not None:
        try:
            keys = [k async for k in client.scan_iter("rl:*")]
            if keys:
                await client.delete(*keys)
        except Exception:
            pass
