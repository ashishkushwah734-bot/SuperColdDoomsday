import asyncio
import math
import time
import uuid
from collections import deque
from dataclasses import dataclass
from typing import Protocol

from fastapi import HTTPException, Request, status

# Atomic single-round-trip sliding-window Lua script so check + record cannot race across workers.
_SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now_ms = tonumber(ARGV[1])
local window_ms = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

redis.call('ZREMRANGEBYSCORE', key, 0, now_ms - window_ms)
local count = redis.call('ZCARD', key)
if count >= limit then
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local retry_ms = window_ms
    if oldest[2] ~= nil then
        retry_ms = math.max(100, window_ms - (now_ms - tonumber(oldest[2])))
    end
    return {0, 0, retry_ms}
end

redis.call('ZADD', key, now_ms, member)
redis.call('PEXPIRE', key, window_ms)
return {1, limit - count - 1, 0}
"""


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    remaining: int
    retry_after_seconds: int


class RateLimiterBackend(Protocol):
    async def check(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision: ...


class RedisLuaRateLimiter:
    def __init__(self, redis_client: object) -> None:
        self._redis = redis_client
        self._script = self._redis.register_script(_SLIDING_WINDOW_LUA)

    async def check(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        now_ms = int(time.time() * 1000)
        window_ms = max(1000, window_seconds * 1000)
        member = f"{now_ms}:{uuid.uuid4().hex[:10]}"
        allowed, remaining, retry_ms = await self._script(
            keys=[f"rl:{key}"],
            args=[now_ms, window_ms, limit, member],
        )
        retry_after = max(1, math.ceil(int(retry_ms) / 1000)) if not int(allowed) else 0
        return RateLimitDecision(
            allowed=bool(int(allowed)),
            remaining=max(0, int(remaining)),
            retry_after_seconds=retry_after,
        )


class InMemorySlidingWindowLimiter:
    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = {}
        self._lock = asyncio.Lock()

    async def check(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        now = time.monotonic()
        cutoff = now - max(1, window_seconds)
        async with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = deque()
                self._buckets[key] = bucket
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, math.ceil(window_seconds - (now - bucket[0])))
                return RateLimitDecision(
                    allowed=False, remaining=0, retry_after_seconds=retry_after
                )
            bucket.append(now)
            return RateLimitDecision(
                allowed=True,
                remaining=max(0, limit - len(bucket)),
                retry_after_seconds=0,
            )


def extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


async def enforce_rate_limit(
    request: Request,
    scope: str,
    limit: int,
    window_seconds: int = 60,
    subject: str | None = None,
) -> None:
    limiter: RateLimiterBackend | None = getattr(request.app.state, "rate_limiter", None)
    if limiter is None:
        return
    identity = subject or extract_client_ip(request)
    decision = await limiter.check(
        f"{scope}:{identity}", limit=limit, window_seconds=window_seconds
    )
    if not decision.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please wait briefly before trying again.",
            headers={
                "Retry-After": str(decision.retry_after_seconds),
                "X-RateLimit-Remaining": "0",
            },
        )
