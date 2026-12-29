from fastapi import Request
from redis import Redis, RedisError
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.config import STORE_ID, Settings
from app.errors import ApiError

SLIDING_WINDOW = """
local key = KEYS[1]
local limit = tonumber(ARGV[1])
local window = tonumber(ARGV[2]) * 1000
local clock = redis.call('TIME')
local now = clock[1] * 1000 + math.floor(clock[2] / 1000)

local state = redis.call('HMGET', key, 'start', 'current', 'previous')
local start = tonumber(state[1]) or now
local current = tonumber(state[2]) or 0
local previous = tonumber(state[3]) or 0

-- Rotate on the first request after a boundary.
if now >= start + 2 * window then
    start, current, previous = now, 0, 0
elseif now >= start + window then
    start, current, previous = start + window, 0, current
end

-- Only the overlapping fraction of the previous window counts.
local remaining = start + window - now
local usage = current + previous * remaining / window
if usage + 1 <= limit then
    redis.call('HSET', key, 'start', start, 'current', current + 1, 'previous', previous)
    redis.call('PEXPIRE', key, remaining + window)
    return 0
end

-- Return seconds until one request fits, assuming no competing writes.
local wait
if current >= limit then
    -- Current writes begin to decay only after the next boundary.
    wait = remaining + window * (current + 1 - limit) / current
else
    wait = remaining - window * (limit - current - 1) / previous
end
return math.max(1, math.ceil(wait / 1000))
"""


def make_redis(settings: Settings) -> Redis:
    return Redis.from_url(
        str(settings.redis_url),
        socket_connect_timeout=0.5,
        socket_timeout=0.5,
        retry=Retry(NoBackoff(), 0),
    )


def limit_writes(request: Request) -> None:
    if request.method == "GET":
        return
    settings: Settings = request.app.state.settings
    try:
        retry_after = request.app.state.redis.eval(
            SLIDING_WINDOW,
            1,
            f"orders:writes:sliding:{STORE_ID}:{settings.write_window_seconds}",
            settings.write_limit,
            settings.write_window_seconds,
        )
    except RedisError:
        raise ApiError(503, "SERVICE_UNAVAILABLE") from None
    if retry_after:
        raise ApiError(429, "RATE_LIMITED", headers={"Retry-After": str(retry_after)})
