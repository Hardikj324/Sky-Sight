import aioredis
import asyncio

redis = None

async def init_redis():
    global redis

    redis = await aioredis.from_url("redis://localhost",decode_responses=True)

async def cache_set(key:str,value:str,ex:int=300):
    if redis is None:
        await init_redis()
    await redis.set(key,value,ex=ex)

async def cache_get(key: str):
    if redis is None:
        await init_redis()
    return await redis.get(key)

