from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from backend.utils.security import decode_token
from backend.services.weather_services import get_comprehensive_weather_data
from backend.services.cache_service import cache_get, cache_set
import asyncio
import json

router = APIRouter(prefix="/world", tags=["world"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

# ── 20 iconic world cities ─────────────────────────────────────
WORLD_CITIES = [
    {"name": "New York",      "lat": 40.7128,  "lon": -74.0060,  "emoji": "🗽", "country": "USA"},
    {"name": "London",        "lat": 51.5074,  "lon": -0.1278,   "emoji": "🎡", "country": "UK"},
    {"name": "Tokyo",         "lat": 35.6762,  "lon": 139.6503,  "emoji": "⛩️", "country": "Japan"},
    {"name": "Paris",         "lat": 48.8566,  "lon": 2.3522,    "emoji": "🗼", "country": "France"},
    {"name": "Dubai",         "lat": 25.2048,  "lon": 55.2708,   "emoji": "🏙️", "country": "UAE"},
    {"name": "Sydney",        "lat": -33.8688, "lon": 151.2093,  "emoji": "🦘", "country": "Australia"},
    {"name": "Mumbai",        "lat": 19.0760,  "lon": 72.8777,   "emoji": "🌊", "country": "India"},
    {"name": "Singapore",     "lat": 1.3521,   "lon": 103.8198,  "emoji": "🦁", "country": "Singapore"},
    {"name": "Cairo",         "lat": 30.0444,  "lon": 31.2357,   "emoji": "🏛️", "country": "Egypt"},
    {"name": "Rio de Janeiro","lat": -22.9068, "lon": -43.1729,  "emoji": "🎭", "country": "Brazil"},
    {"name": "Moscow",        "lat": 55.7558,  "lon": 37.6173,   "emoji": "🏰", "country": "Russia"},
    {"name": "Toronto",       "lat": 43.6532,  "lon": -79.3832,  "emoji": "🍁", "country": "Canada"},
    {"name": "Cape Town",     "lat": -33.9249, "lon": 18.4241,   "emoji": "🌍", "country": "South Africa"},
    {"name": "Bangkok",       "lat": 13.7563,  "lon": 100.5018,  "emoji": "🛕", "country": "Thailand"},
    {"name": "Berlin",        "lat": 52.5200,  "lon": 13.4050,   "emoji": "🎸", "country": "Germany"},
    {"name": "Mexico City",   "lat": 19.4326,  "lon": -99.1332,  "emoji": "🌮", "country": "Mexico"},
    {"name": "Seoul",         "lat": 37.5665,  "lon": 126.9780,  "emoji": "🎎", "country": "South Korea"},
    {"name": "Istanbul",      "lat": 41.0082,  "lon": 28.9784,   "emoji": "🕌", "country": "Turkey"},
    {"name": "Buenos Aires",  "lat": -34.6037, "lon": -58.3816,  "emoji": "💃", "country": "Argentina"},
    {"name": "Lagos",         "lat": 6.5244,   "lon": 3.3792,    "emoji": "🌞", "country": "Nigeria"},
]

PULSE_CACHE_KEY = "world:pulse:all"
PULSE_CACHE_TTL = 300  # Cache the full pulse for 5 minutes


@router.get("/pulse")
async def get_world_pulse(token: str = Depends(oauth2_scheme)):
    """Fetch live weather for 20 iconic world cities — cached for 5 minutes."""
    payload = decode_token(token)
    if not payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    # ── Check full-response cache first ───────────────────────
    cached_pulse = await cache_get(PULSE_CACHE_KEY)
    if cached_pulse:
        return json.loads(cached_pulse)

    # ── Fetch all cities concurrently (sem=10 to respect API) ─
    sem = asyncio.Semaphore(10)

    async def fetch_city(city: dict):
        async with sem:
            try:
                data = await get_comprehensive_weather_data(lat=city["lat"], lon=city["lon"])
                if data:
                    return {
                        "name": city["name"],
                        "country": city["country"],
                        "emoji": city["emoji"],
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
            return None

    results = await asyncio.gather(*[fetch_city(c) for c in WORLD_CITIES], return_exceptions=False)
    cities = [r for r in results if r is not None]

    response = {"cities": cities, "total": len(cities)}

    # ── Cache the full response ────────────────────────────────
    await cache_set(PULSE_CACHE_KEY, json.dumps(response), ex=PULSE_CACHE_TTL)

    return response
