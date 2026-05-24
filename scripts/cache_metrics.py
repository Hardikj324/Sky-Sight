import asyncio
import redis.asyncio as aioredis
from colorama import Fore, Style, init

init(autoreset=True)

async def print_cache_metrics():
    # Connect to the local Redis instance (adjust URL if needed for your prod environment)
    client = aioredis.from_url("redis://localhost", decode_responses=True)
    
    try:
        hits = await client.get("metrics:cache:hits")
        misses = await client.get("metrics:cache:misses")
        
        hits = int(hits) if hits else 0
        misses = int(misses) if misses else 0
        total_requests = hits + misses
        
        if total_requests == 0:
            print("No cache metrics recorded yet. Make some requests to the application first!")
            return
            
        hit_rate = (hits / total_requests) * 100
        
        print("\n" + "="*40)
        print(f"       {Fore.CYAN}CACHE PERFORMANCE METRICS{Style.RESET_ALL}       ")
        print("="*40)
        print(f"Total Weather API Requests: {total_requests}")
        print(f"Cache Hits (Served from Memory): {Fore.GREEN}{hits}{Style.RESET_ALL}")
        print(f"Cache Misses (Sent to Open-Meteo): {Fore.RED}{misses}{Style.RESET_ALL}")
        print("-" * 40)
        
        print(f"External API Requests Prevented: {Fore.YELLOW}{hit_rate:.2f}%{Style.RESET_ALL}\n")
        
        print(f"💡 {Fore.MAGENTA}Resume Framing Example:{Style.RESET_ALL}")
        print(f"\"Engineered a highly available Node/FastAPI backend using Redis. Implemented intelligent")
        print(f"caching strategies that prevented {hits} redundant outbound requests, driving down")
        print(f"external API loads by {hit_rate:.1f}% and maintaining sub-millisecond data retrieval speeds.\"\n")
        
    finally:
        await client.aclose()

if __name__ == "__main__":
    asyncio.run(print_cache_metrics())
