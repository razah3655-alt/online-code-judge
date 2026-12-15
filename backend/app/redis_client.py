import redis

from app.config import get_settings

# Reads block for up to 5 seconds in the worker, so the socket timeout must be longer than that.
client = redis.Redis.from_url(
    get_settings().redis_url, decode_responses=True, socket_connect_timeout=2, socket_timeout=10
)


def hit_limit(key: str, limit: int, seconds: int) -> bool:
    """Count one action and say whether the limit is now exceeded (fixed time window)."""
    full_key = f"limit:{key}"
    with client.pipeline() as pipe:
        pipe.set(full_key, 0, ex=seconds, nx=True)
        pipe.incr(full_key)
        count = pipe.execute()[1]
    return count > limit
