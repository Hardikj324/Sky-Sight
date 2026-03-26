import httpx
import requests
import json
from backend.utils.converters import calculate_aqi_pm25,city_to_coordinates,map_weather_code_to_description
from datetime import datetime, timedelta
from backend.schemas.weather import (
    ComprehensiveWeatherResponse,
    CurrentWeatherDetails,
    HourlyForecastItem,
    DailyForecastItem,
    AirQualityDetails,
)
from typing import List
from .cache_service import cache_set

city = "Delhi"
lat,lon = city_to_coordinates(city)
print(f"City: {city}, Latitude: {lat}, Longitude: {lon}")

async def get_comprehensive_weather_data(lat:float,lon:float):
    try:
        async with httpx.AsyncClient() as client:
            forecast_url = (
                f"https://api.open-meteo.com/v1/forecast?"
                f"latitude={lat}&longitude={lon}&timezone=auto&forecast_days=7"
                f"&current_weather=true"
                f"&hourly=temperature_2m,apparent_temperature,weather_code,precipitation_probability,precipitation,wind_speed_10m,wind_gusts_10m,cloud_cover,uv_index,visibility"
                f"&daily=weather_code,temperature_2m_max,temperature_2m_min,apparent_temperature_max,apparent_temperature_min,precipitation_sum,precipitation_probability_max,wind_speed_10m_max,sunrise,sunset,uv_index_max,moon_phase"
            )
            forecast_response = await client.get(forecast_url, timeout=10)
            forecast_response.raise_for_status()
            forecast_data = forecast_response.json()

            aq_url = (
                f"https://api.open-meteo.com/v1/air-quality?" # Note: Use settings for base URL
                f"latitude={lat}&longitude={lon}&hourly=pm2_5,pm10,nitrogen_dioxide,ozone&timezone=auto"
            )
            aq_response = await client.get(aq_url, timeout=5)
            aq_response.raise_for_status()
            aq_data = aq_response.json()

            current_weather_raw = forecast_data["current_weather"]
            hourly_data_raw = forecast_data["hourly"]
            daily_data_raw = forecast_data["daily"]

            current_time_str = current_weather_raw["time"]
            try:
                current_index = hourly_data_raw["time"].index(current_time_str)
            except ValueError:
                print(f"Current weather time {current_time_str} not found in hourly data. Using index 0.")
                current_index = 0

            current_details = CurrentWeatherDetails(
                temperature=current_weather_raw["temperature"],
                feels_like=hourly_data_raw["apparent_temperature"][current_index],
                weather_code=current_weather_raw["weathercode"],
                condition_description=map_weather_code_to_description(current_weather_raw["weathercode"]),
                wind_speed=current_weather_raw["windspeed"],
                wind_direction=current_weather_raw["winddirection"],
                humidity=hourly_data_raw["relative_humidity_2m"][current_index],
                pressure=hourly_data_raw["pressure_msl"][current_index],
                visibility=hourly_data_raw["visibility"][current_index],
                uv_index=hourly_data_raw["uv_index"][current_index],
                is_day=current_weather_raw["is_day"] == 1,
            )

            # --- Process Today's Summary (Daily Index 0) ---
            today_summary_item = DailyForecastItem(
                date=daily_data_raw["time"][0],
                weather_code=daily_data_raw["weather_code"][0],
                condition_description=map_weather_code_to_description(daily_data_raw["weather_code"][0]),
                temperature_max=daily_data_raw["temperature_2m_max"][0],
                temperature_min=daily_data_raw["temperature_2m_min"][0],
                apparent_temperature_max=daily_data_raw["apparent_temperature_max"][0],
                apparent_temperature_min=daily_data_raw["apparent_temperature_min"][0],
                precipitation_sum=daily_data_raw["precipitation_sum"][0],
                precipitation_probability_max=daily_data_raw["precipitation_probability_max"][0],
                wind_speed_max=daily_data_raw["wind_speed_10m_max"][0],
                sunrise=daily_data_raw["sunrise"][0],
                sunset=daily_data_raw["sunset"][0],
                uv_index_max=daily_data_raw["uv_index_max"][0],
                moon_phase=daily_data_raw["moon_phase"][0],
            )

            # --- Process Hourly Forecast (next 24 hours from current_index) ---
            hourly_forecast_list: List[HourlyForecastItem] = []
            for i in range(current_index, min(current_index + 24, len(hourly_data_raw["time"]))):
                hourly_forecast_list.append(
                    HourlyForecastItem(
                        time=hourly_data_raw["time"][i],
                        temperature=hourly_data_raw["temperature_2m"][i],
                        feels_like=hourly_data_raw["apparent_temperature"][i],
                        weather_code=hourly_data_raw["weather_code"][i],
                        condition_description=map_weather_code_to_description(hourly_data_raw["weather_code"][i]),
                        precipitation_probability=hourly_data_raw["precipitation_probability"][i],
                        precipitation=hourly_data_raw["precipitation"][i],
                        wind_speed=hourly_data_raw["wind_speed_10m"][i],
                        wind_gusts=hourly_data_raw["wind_gusts_10m"][i],
                        cloud_cover=hourly_data_raw["cloud_cover"][i],
                        uv_index=hourly_data_raw["uv_index"][i],
                        visibility=hourly_data_raw["visibility"][i],
                        is_day=hourly_data_raw["is_day"][i] == 1,
                    )
                )

            # --- Process Daily Forecast (next 6 days, excluding today) ---
            daily_forecast_list: List[DailyForecastItem] = []
            for i in range(1, len(daily_data_raw["time"])): # Start from index 1 for tomorrow
                daily_forecast_list.append(
                    DailyForecastItem(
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
                        sunrise=daily_data_raw["sunrise"][i],
                        sunset=daily_data_raw["sunset"][i],
                        uv_index_max=daily_data_raw["uv_index_max"][i],
                        moon_phase=daily_data_raw["moon_phase"][i],
                    )
                )

            # --- Process Air Quality ---
            air_quality_details = AirQualityDetails(
                pm25=aq_data["hourly"]["pm2_5"][current_index] if aq_data.get("hourly") and aq_data["hourly"]["pm2_5"] else None,
                aqi_pm25=calculate_aqi_pm25(aq_data["hourly"]["pm2_5"][current_index]) if aq_data.get("hourly") and aq_data["hourly"]["pm2_5"] else None,
                pm10=aq_data["hourly"]["pm10"][current_index] if aq_data.get("hourly") and aq_data["hourly"]["pm10"] else None,
                nitrogen_dioxide=aq_data["hourly"]["nitrogen_dioxide"][current_index] if aq_data.get("hourly") and aq_data["hourly"]["nitrogen_dioxide"] else None,
                ozone=aq_data["hourly"]["ozone"][current_index] if aq_data.get("hourly") and aq_data["hourly"]["ozone"] else None,
            )


            final_response = ComprehensiveWeatherResponse(
                latitude=lat,
                longitude=lon,
                elevation=forecast_data["elevation"],
                current=current_details,
                today_summary=today_summary_item,
                hourly_forecast=hourly_forecast_list,
                daily_forecast=daily_forecast_list,
                air_quality=air_quality_details,
            )
            cache_key = f"weather:{lat}:{lon}"
            await cache_set(cache_key, final_response.model_dump_json(), ex=300)
            print(f"Fetched and cached comprehensive weather for {lat},{lon}.")
            return final_response

    except httpx.HTTPStatusError as e:
        print(f"HTTP error during comprehensive weather fetch: {e.response.status_code} - {e.response.text}")
        return None
    except httpx.RequestError as e:
        print(f"Network error during comprehensive weather fetch: {e}")
        return None
    except Exception as e:
        print(f"Unexpected error in comprehensive weather service: {e}", exc_info=True)
        return None