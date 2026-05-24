import asyncio
import time
import os
import sys

# Add the project root to sys.path so 'backend' can be resolved
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from backend.services.weather_services import get_comprehensive_weather_data
from backend.services.cache_service import init_redis, close_redis

async def main():
    print("Initializing Redis...")
    await init_redis()
    
    print("\n--- Direct Backend Function Test ---")
    start = time.perf_counter()
    res1 = await get_comprehensive_weather_data(26.9, 75.7, as_response=True)
    end = time.perf_counter()
    print(f"Call 1 (Likely Cache Hit if done after bench): {(end - start) * 1000:.2f} ms")

    start = time.perf_counter()
    res2 = await get_comprehensive_weather_data(26.9, 75.7, as_response=True)
    end = time.perf_counter()
    print(f"Call 2 (Guaranteed Cache Hit): {(end - start) * 1000:.2f} ms")
    
    await close_redis()

if __name__ == "__main__":
    asyncio.run(main())
