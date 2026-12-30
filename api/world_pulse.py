from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from fastapi.security import OAuth2PasswordBearer
from backend.utils.security import decode_token
from backend.services.weather_services import get_comprehensive_weather_data
from backend.services.cache_service import cache_get, cache_set
import asyncio
import json
import time

router = APIRouter(prefix="/world", tags=["world"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

# ── 20 iconic world cities ─────────────────────────────────────
WORLD_CITIES = [
    {"name": "New York",      "lat": 40.7128,  "lon": -74.0060,  "country": "USA"},
    {"name": "London",        "lat": 51.5074,  "lon": -0.1278,   "country": "UK"},
    {"name": "Tokyo",         "lat": 35.6762,  "lon": 139.6503,  "country": "Japan"},
    {"name": "Paris",         "lat": 48.8566,  "lon": 2.3522,    "country": "France"},
    {"name": "Dubai",         "lat": 25.2048,  "lon": 55.2708,   "country": "UAE"},
    {"name": "Sydney",        "lat": -33.8688, "lon": 151.2093,  "country": "Australia"},
    {"name": "Mumbai",        "lat": 19.0760,  "lon": 72.8777,   "country": "India"},
    {"name": "Singapore",     "lat": 1.3521,   "lon": 103.8198,  "country": "Singapore"},
    {"name": "Cairo",         "lat": 30.0444,  "lon": 31.2357,   "country": "Egypt"},
    {"name": "Rio",           "lat": -22.9068, "lon": -43.1729,  "country": "Brazil"},
    {"name": "Moscow",        "lat": 55.7558,  "lon": 37.6173,   "country": "Russia"},
    {"name": "Toronto",       "lat": 43.6532,  "lon": -79.3832,  "country": "Canada"},
    {"name": "Cape Town",     "lat": -33.9249, "lon": 18.4241,   "country": "South Africa"},
    {"name": "Bangkok",       "lat": 13.7563,  "lon": 100.5018,  "country": "Thailand"},
    {"name": "Berlin",        "lat": 52.5200,  "lon": 13.4050,   "country": "Germany"},
    {"name": "Mexico City",   "lat": 19.4326,  "lon": -99.1332,  "country": "Mexico"},
    {"name": "Seoul",         "lat": 37.5665,  "lon": 126.9780,  "country": "South Korea"},
    {"name": "Istanbul",      "lat": 41.0082,  "lon": 28.9784,   "country": "Turkey"},
    {"name": "Buenos Aires",  "lat": -34.6037, "lon": -58.3816,  "country": "Argentina"},
    {"name": "Lagos",         "lat": 6.5244,   "lon": 3.3792,    "country": "Nigeria"},
]

PULSE_CACHE_KEY = "world:pulse:all"
PULSE_CACHE_TTL = 3600  # Cache the full pulse for 1 hour (Open-Meteo updates hourly)

_is_refreshing = False

async def rebuild_pulse_cache():
    global _is_refreshing
    if _is_refreshing:
        return
    _is_refreshing = True
    try:
        sem = asyncio.Semaphore(5)

        async def fetch_city(city: dict, retry: bool = True):
            async with sem:
                try:
                    data = await get_comprehensive_weather_data(lat=city["lat"], lon=city["lon"])
                    if data:
                        return {
                            "name": city["name"],
                            "country": city["country"],
                            "lat": city["lat"],
                            "lon": city["lon"],
                            "temperature": data.current.temperature,
                            "feels_like": data.current.feels_like,
                            "condition": data.current.condition_description,
                            "weather_code": data.current.weather_code,
                            "is_day": data.current.is_day,
                            "humidity": data.current.humidity,
                            "wind_speed": data.current.wind_speed,
                            "uv_index": data.current.uv_index,
                            "timezone": data.timezone,
                        }
                except Exception as e:
                    print(f"Error fetching pulse city {city['name']}: {e}")

                # ── Retry once after a short delay ────────────────────
                if retry:
                    print(f"Retrying {city['name']}...")
                    await asyncio.sleep(1)
                    return await fetch_city(city, retry=False)

                print(f"[WARN] Giving up on {city['name']} after retry.")
                return None

        results = await asyncio.gather(*[fetch_city(c) for c in WORLD_CITIES], return_exceptions=False)
        cities = [r for r in results if r is not None]
        
        response = {"cities": cities, "total": len(cities)}
        
        # Cache with timestamp, set long hard TTL (e.g. 24 hours)
        cached_data = {
            "fetched_at": time.time(),
            "payload": response
        }
        await cache_set(PULSE_CACHE_KEY, json.dumps(cached_data), ex=86400)
        return response
    except Exception as e:
        print(f"Error rebuilding pulse cache: {e}")
    finally:
        _is_refreshing = False


@router.get("/pulse")
async def get_world_pulse(background_tasks: BackgroundTasks, token: str = Depends(oauth2_scheme)):
    """Fetch live weather for 20 iconic world cities — cached with SWR strategy."""
    payload = decode_token(token)
    if not payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    # ── Check full-response cache first ───────────────────────
    cached_pulse = await cache_get(PULSE_CACHE_KEY)

    if cached_pulse:
        try:
            cached_data = json.loads(cached_pulse)
            fetched_at = cached_data.get("fetched_at", 0)
            data_payload = cached_data.get("payload")
            
            # If the schema is older structure without fetched_at, force rebuild
            if fetched_at == 0 or data_payload is None:
                raise ValueError("Old cache schema detected")
                
            age = time.time() - fetched_at
            
            # If older than 15 minutes, trigger background update
            if age > PULSE_CACHE_TTL and not _is_refreshing:
                print(f"[CACHE] Pulse cache is stale (age: {age:.1f}s). Triggering background refresh...")
                background_tasks.add_task(rebuild_pulse_cache)
                
            return data_payload
        except Exception as e:
            print(f"[CACHE] Error parsing cache or old schema format ({e}). Rebuilding synchronously...")

    # ── Cold start / complete cache miss: synchronous rebuild ──
    return await rebuild_pulse_cache()
