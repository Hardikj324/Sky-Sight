import httpx
import requests
import json
from backend.utils.converters import calculate_aqi_pm25,city_to_coordinates
from datetime import datetime, timedelta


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
                f"&daily=weather_code,temperature_2m_max,temperature_2m_min,apparent_temperature_max,apparent_temperature_min,precipitation_sum,precipitation_probability_max,wind_speed_10m_max,sunrise,sunset,uv_index_max"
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

            current_temp = forecast_data["current_weather"]["temperature"]
            current_weather_code = forecast_data["current_weather"]["weathercode"]
            forecast_days = forecast_data["hourley"]
            


    except httpx.HTTPStatusError as e:

