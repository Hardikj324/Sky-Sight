import redis.asyncio as aioredis
from typing import Optional

# Module-level Redis client — initialized once at app startup
redis_client: Optional[aioredis.Redis] = None

# Dedicated Pub/Sub client — MUST be separate from cache client.
# Pub/Sub subscriptions block the connection so they cannot share
# a client with regular GET/SET cache operations.
pubsub_client: Optional[aioredis.Redis] = None


async def init_redis(url: str = "redis://localhost"):
    """Called once at application startup via lifespan."""
    global redis_client, pubsub_client
    try:
        redis_client = aioredis.from_url(
            url,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
        # Separate connection pool for Pub/Sub — never share with cache client
        pubsub_client = aioredis.from_url(
            url,
            decode_responses=True,
        )
        # Verify connection is alive
        await redis_client.ping()
        print("[OK] Redis connected successfully.")
    except Exception as e:
        print(f"[WARN] Redis unavailable ({e}). Caching disabled - app will still work.")
        redis_client = None
        pubsub_client = None


async def close_redis():
    """Called at application shutdown."""
    global redis_client, pubsub_client
    if redis_client:
        await redis_client.aclose()
        redis_client = None
    if pubsub_client:
        await pubsub_client.aclose()
        pubsub_client = None


async def get_pubsub_client() -> Optional[aioredis.Redis]:
    """Returns the dedicated Pub/Sub Redis client."""
    return pubsub_client


async def cache_set(key: str, value: str, ex: int = 300):
    """Store a value in Redis. Silently skips if Redis is unavailable."""
    if redis_client is None:
        return
    try:
        await redis_client.set(key, value, ex=ex)
    except Exception as e:
        print(f"Cache set error (non-critical): {e}")


async def cache_get(key: str) -> Optional[str]:
    """Retrieve a value from Redis. Returns None if unavailable or not found."""
    if redis_client is None:
        return None
    try:
        return await redis_client.get(key)
    except Exception as e:
        print(f"Cache get error (non-critical): {e}")
        return None


async def cache_delete(key: str):
    """Explicitly delete a key from Redis. Silently skips if Redis is unavailable."""
    if redis_client is None:
        return
    try:
        await redis_client.delete(key)
    except Exception as e:
        print(f"Cache delete error (non-critical): {e}")