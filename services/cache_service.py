import redis.asyncio

redis_client = None

async def init_redis():
    global redis_client
    redis_client = await redis.asyncio.from_url("redis://localhost", decode_responses=True)

async def cache_set(key: str, value: str, ex: int = 300):
    global redis_client
    if redis_client is None:
        await init_redis()
    await redis_client.set(key, value, ex=ex)

async def cache_get(key: str):
    global redis_client
    if redis_client is None:
        await init_redis()
    return await redis_client.get(key)