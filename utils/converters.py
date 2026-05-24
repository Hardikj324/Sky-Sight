from backend.services.cache_service import cache_get, cache_set
import json

async def city_to_coordinates(city: str):
    # ── 1. Check Redis Cache ───────────────────────────────────
    cache_key = f"geo:{city.lower().replace(' ', '_')}"
    cached_geo = await cache_get(cache_key)
    if cached_geo:
        # print(f"📍 GEO CACHE HIT for {city}")
        data = json.loads(cached_geo)
        return data["lat"], data["lon"]

    # ── 2. Async External API Call ─────────────────────────────
    import httpx
    
    try:
        geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={city}&count=1"
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(geo_url)
            response.raise_for_status() # Crash safely if API is down
            geo_data = response.json()


        if not geo_data.get("results"):
            raise ValueError(f"City '{city}' not found")

        lat = geo_data["results"][0]["latitude"]
        lon = geo_data["results"][0]["longitude"]
    except ValueError as ve:
        # Re-raise the "not found" error directly
        raise ve
    except Exception as e:
        print(f"[GEOCODING ERROR] Failed to fetch coordinates for {city}: {e}")
        raise ValueError(f"Failed to fetch coordinates for '{city}' due to an external API error.")

    # ── 3. Save to Cache (Cities don't move, so we cache for a long time) ──
    await cache_set(cache_key, json.dumps({"lat": lat, "lon": lon}), ex=86400) # 24 hours
    
    return lat, lon

def calculate_aqi_pm25(concentration):
    breakpoints = [
        (0, 30, 0, 50),
        (31, 60, 51, 100),
        (61, 90, 101, 200),
        (91, 120, 201, 300),
        (121, 250, 301, 400),
        (251, 500, 401, 500)
    ]
    for BP_LO, BP_HI, I_LO, I_HI in breakpoints:
        if BP_LO <= concentration <= BP_HI:
            return round(((I_HI - I_LO) / (BP_HI - BP_LO)) * (concentration - BP_LO) + I_LO)
    if concentration > 500:  # extrapolate beyond Severe
        BP_LO, BP_HI, I_LO, I_HI = breakpoints[-1]
        return round(((I_HI - I_LO) / (BP_HI - BP_LO)) * (concentration - BP_LO) + I_LO)
    return None

def map_weather_code_to_description(code: int) -> str:
    weather_map = {
        0: "Clear sky",
        1: "Mainly clear",
        2: "Partly cloudy",
        3: "Overcast",
        45: "Fog",
        48: "Depositing rime fog",
        51: "Light drizzle",
        53: "Moderate drizzle",
        55: "Dense drizzle",
        56: "Light freezing drizzle",
        57: "Dense freezing drizzle",
        61: "Slight rain",
        63: "Moderate rain",
        65: "Heavy rain",
        66: "Light freezing rain",
        67: "Heavy freezing rain",
        71: "Slight snow fall",
        73: "Moderate snow fall",
        75: "Heavy snow fall",
        77: "Snow grains",
        80: "Slight rain showers",
        81: "Moderate rain showers",
        82: "Violent rain showers",
        85: "Slight snow showers",
        86: "Heavy snow showers",
        95: "Thunderstorm (slight or moderate)",
        96: "Thunderstorm with slight hail",
        99: "Thunderstorm with heavy hail"
    }
    return weather_map.get(code, "Unknown weather code")