from fastapi import Request
from redis import Redis, RedisError
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.config import STORE_ID, Settings
from app.errors import ApiError

WINDOW_SCRIPT = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return {count, redis.call('PTTL', KEYS[1])}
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
        count, ttl_ms = request.app.state.redis.eval(
            WINDOW_SCRIPT, 1, f"orders:writes:{STORE_ID}", settings.write_window_seconds
        )
    except RedisError:
        raise ApiError(503, "SERVICE_UNAVAILABLE") from None
    if count > settings.write_limit:
        seconds = max(1, (ttl_ms + 999) // 1000)
        raise ApiError(429, "RATE_LIMITED", headers={"Retry-After": str(seconds)})
