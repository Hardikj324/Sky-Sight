from pydantic import BaseModel,Field
from typing import Optional,List
from __future__ import annotations

class CurrentLocationUpdateRequest(BaseModel):
    current_latitude:float
    current_longitude:float

class SavedSlotsUpdateRequest(BaseModel):
    slot1: Optional[str] = Field(None, max_length=100, description="Saved location name for slot 1")
    slot2: Optional[str] = Field(None, max_length=100, description="Saved location name for slot 2")
    slot3: Optional[str] = Field(None, max_length=100, description="Saved location name for slot 3")
    slot4: Optional[str] = Field(None, max_length=100, description="Saved location name for slot 4")

class UserLocationPreferencesResponse(BaseModel):
    current_latitude: Optional[float]
    current_longitude: Optional[float]
    slot1_name: Optional[str]
    slot2_name: Optional[str]
    slot3_name: Optional[str]
    slot4_name: Optional[str]

class SavedLocationItemWithWeather(BaseModel):
    name: str 
    latitude: float
    longitude: float
    current_weather_data: "ComprehensiveWeatherResponse"

class AllSavedLocationsWithWeatherResponse(BaseModel):
    locations: List[SavedLocationItemWithWeather]

from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Optional, List

class CurrentWeatherDetails(BaseModel):
    temperature: float
    feels_like: float
    weather_code: int
    condition_description: str
    wind_speed: float
    wind_direction: float
    humidity: float
    pressure: float
    visibility: float
    uv_index: float
    is_day: bool

class HourlyForecastItem(BaseModel):
    time: str
    temperature: float
    feels_like: float
    weather_code: int
    condition_description: str
    precipitation_probability: float
    precipitation: float
    wind_speed: float
    wind_gusts: float
    cloud_cover: float
    uv_index: float
    visibility: float
    is_day: bool

class DailyForecastItem(BaseModel):
    date: str
    weather_code: int
    condition_description: str
    temperature_max: float
    temperature_min: float
    apparent_temperature_max: float
    apparent_temperature_min: float
    precipitation_sum: float
    precipitation_probability_max: float
    wind_speed_max: float
    sunrise: str
    sunset: str
    uv_index_max: float
    moon_phase: int

class AirQualityDetails(BaseModel):
    pm25: Optional[float]
    aqi_pm25: Optional[float]
    pm10: Optional[float]
    nitrogen_dioxide: Optional[float]
    ozone: Optional[float]

# --- Main Comprehensive Weather Response (Pollen field removed) ---
class ComprehensiveWeatherResponse(BaseModel):
    latitude: float
    longitude: float
    elevation: float

    current: CurrentWeatherDetails
    today_summary: DailyForecastItem

    hourly_forecast: List[HourlyForecastItem]
    daily_forecast: List[DailyForecastItem]

    air_quality: AirQualityDetails
    # pollen: Optional[PollenDetails] = None # REMOVED