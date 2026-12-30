import httpx
import json
import traceback
from backend.utils.converters import calculate_aqi_pm25, city_to_coordinates, map_weather_code_to_description
from datetime import datetime
from backend.schemas.weather import (
    ComprehensiveWeatherResponse,
    CurrentWeatherDetails,
    HourlyForecastItem,
    DailyForecastItem,
    AirQualityDetails,
)
from typing import List, Optional
from .cache_service import cache_set, cache_get

# ── Module-level shared client ─────────────────────────────────
# Falls back to creating one if the app state isn't available (e.g., in tests)
_fallback_client: Optional[httpx.AsyncClient] = None


def _get_client() -> httpx.AsyncClient:
    """Return the shared HTTP client from app state, or a fallback."""
    global _fallback_client
    try:
        # Try to get the shared client initialized at startup
        from backend.main import shared_http_client
        if shared_http_client and not shared_http_client.is_closed:
            return shared_http_client
    except (ImportError, AttributeError):
        pass

    # Fallback: create a client if needed (e.g., during tests)
    if _fallback_client is None or _fallback_client.is_closed:
        _fallback_client = httpx.AsyncClient(
            limits=httpx.Limits(max_keepalive_connections=10, max_connections=20),
            timeout=httpx.Timeout(15.0, connect=5.0),
        )
    return _fallback_client



async def get_comprehensive_weather_data(lat, lon):
    api_lat = round(lat, 1)
    api_lon = round(lon, 1)
    cache_key = f"weather:{round(lat, 3)}:{round(lon, 3)}"
    
    try:
        cached_data = await cache_get(cache_key)
        if cached_data:
            return ComprehensiveWeatherResponse.model_validate_json(cached_data)
    except Exception as e:
        print(f"Cache get error: {e}")

    # ── Fetch from Open-Meteo ──────────────────────────────────
    try:
        client = _get_client()

        forecast_url = (
            f"https://api.open-meteo.com/v1/forecast?"
            f"latitude={api_lat}&longitude={api_lon}&timezone=auto&forecast_days=7"
            f"&current_weather=true"
            f"&hourly=temperature_2m,apparent_temperature,weather_code,precipitation_probability,"
            f"precipitation,wind_speed_10m,wind_gusts_10m,cloud_cover,uv_index,visibility,"
            f"relative_humidity_2m,pressure_msl,is_day"
            f"&daily=weather_code,temperature_2m_max,temperature_2m_min,apparent_temperature_max,"
            f"apparent_temperature_min,precipitation_sum,precipitation_probability_max,"
            f"wind_speed_10m_max,wind_direction_10m_dominant,sunrise,sunset,uv_index_max"
        )

        aq_url = (
            f"https://air-quality-api.open-meteo.com/v1/air-quality?"
            f"latitude={api_lat}&longitude={api_lon}&hourly=pm2_5,pm10,nitrogen_dioxide,ozone&timezone=auto"
        )

        # ── Fire both requests concurrently ───────────────────
        import asyncio
        results = await asyncio.gather(
            client.get(forecast_url),
            client.get(aq_url),
            return_exceptions=True,
        )

        forecast_response, aq_response = results

        if isinstance(forecast_response, Exception):
            raise forecast_response
        forecast_response.raise_for_status()
        forecast_data = forecast_response.json()

        aq_data = {}
        if not isinstance(aq_response, Exception):
            try:
                aq_response.raise_for_status()
                aq_data = aq_response.json()
            except Exception as aq_err:
                print(f"Warning: Air quality fetch failed: {aq_err}")

        # ── Parse response ─────────────────────────────────────
        current_weather_raw = forecast_data["current_weather"]
        hourly_data_raw = forecast_data["hourly"]
        daily_data_raw = forecast_data["daily"]

        current_time_str = current_weather_raw["time"]
        try:
            current_index = hourly_data_raw["time"].index(current_time_str)
        except ValueError:
            current_index = 0

        def safe_hourly(key, idx, default=None):
            try:
                return hourly_data_raw[key][idx]
            except (KeyError, IndexError):
                return default

        current_details = CurrentWeatherDetails(
            temperature=current_weather_raw["temperature"],
            feels_like=safe_hourly("apparent_temperature", current_index, 0),
            weather_code=current_weather_raw["weathercode"],
            condition_description=map_weather_code_to_description(current_weather_raw["weathercode"]),
            wind_speed=current_weather_raw["windspeed"],
            wind_direction=current_weather_raw["winddirection"],
            humidity=safe_hourly("relative_humidity_2m", current_index, 0),
            pressure=safe_hourly("pressure_msl", current_index),
            visibility=safe_hourly("visibility", current_index),
            uv_index=safe_hourly("uv_index", current_index),
            is_day=current_weather_raw.get("is_day", 1) == 1,
        )

        def build_daily(i):
            return DailyForecastItem(
                date=daily_data_raw["time"][i],
                weather_code=daily_data_raw["weather_code"][i],
                condition_description=map_weather_code_to_description(daily_data_raw["weather_code"][i]),
                temperature_max=daily_data_raw["temperature_2m_max"][i],
                temperature_min=daily_data_raw["temperature_2m_min"][i],
                apparent_temperature_max=daily_data_raw["apparent_temperature_max"][i],
                apparent_temperature_min=daily_data_raw["apparent_temperature_min"][i],
                precipitation_sum=daily_data_raw["precipitation_sum"][i],
                precipitation_probability_max=daily_data_raw["precipitation_probability_max"][i],
                wind_speed_max=daily_data_raw["wind_speed_10m_max"][i],
                wind_direction_dominant=daily_data_raw.get("wind_direction_10m_dominant", [None])[i],
                sunrise=daily_data_raw["sunrise"][i],
                sunset=daily_data_raw["sunset"][i],
                uv_index_max=daily_data_raw["uv_index_max"][i],
            )

        today_summary_item = build_daily(0)
        daily_forecast_list = [build_daily(i) for i in range(len(daily_data_raw["time"]))]

        hourly_forecast_list: List[HourlyForecastItem] = [
            HourlyForecastItem(
                time=hourly_data_raw["time"][i],
                temperature=safe_hourly("temperature_2m", i, 0),
                feels_like=safe_hourly("apparent_temperature", i),
                weather_code=safe_hourly("weather_code", i, 0),
                condition_description=map_weather_code_to_description(safe_hourly("weather_code", i, 0)),
                precipitation_probability=safe_hourly("precipitation_probability", i),
                precipitation=safe_hourly("precipitation", i),
                wind_speed=safe_hourly("wind_speed_10m", i),
                wind_gusts=safe_hourly("wind_gusts_10m", i),
                cloud_cover=safe_hourly("cloud_cover", i),
                uv_index=safe_hourly("uv_index", i),
                visibility=safe_hourly("visibility", i),
                is_day=safe_hourly("is_day", i, 1) == 1,
            )
            for i in range(current_index, min(current_index + 24, len(hourly_data_raw["time"])))
        ]

        aq_hourly = aq_data.get("hourly", {})
        
        def safe_aq(key):
            try:
                # 1. Try the exact current hour first
                val = aq_hourly[key][current_index]
                if val is not None:
                    return val
                
                # 2. If null (due to API delay), check the previous 1 to 3 hours
                for offset in range(1, 4):
                    fallback_idx = current_index - offset
                    if fallback_idx >= 0 and aq_hourly[key][fallback_idx] is not None:
                        return aq_hourly[key][fallback_idx]
                        
                return None
            except (KeyError, IndexError, TypeError):
                return None

        air_quality_details = AirQualityDetails(
            pm25=safe_aq("pm2_5"),
            aqi_pm25=calculate_aqi_pm25(safe_aq("pm2_5")) if safe_aq("pm2_5") is not None else None,
            pm10=safe_aq("pm10"),
            nitrogen_dioxide=safe_aq("nitrogen_dioxide"),
            ozone=safe_aq("ozone"),
        )

        final_response = ComprehensiveWeatherResponse(
            latitude=lat,
            longitude=lon,
            elevation=forecast_data.get("elevation"),
            timezone=forecast_data.get("timezone"),
            current=current_details,
            today_summary=today_summary_item,
            hourly_forecast=hourly_forecast_list,
            daily_forecast=daily_forecast_list,
            air_quality=air_quality_details,
        )

        
        try:
            # Dump to JSON once
            json_dump = final_response.model_dump_json()
            await cache_set(cache_key, json_dump, ex=3600)  # 1 hour (Open-Meteo updates hourly)
        except Exception as cache_err:
            print(f"Cache set error (non-critical): {cache_err}")
            json_dump = final_response.model_dump_json()

        return final_response

    except httpx.HTTPStatusError as e:
        print(f"HTTP error during weather fetch: {e.response.status_code}")
        return None
    except httpx.RequestError as e:
        print(f"Network error during weather fetch: {e}")
        return None
    except Exception as e:
        print(f"Unexpected error in weather service: {e}")
        traceback.print_exc()
        return None