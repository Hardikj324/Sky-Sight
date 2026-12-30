from __future__ import annotations
from pydantic import BaseModel,Field
from typing import Optional,List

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
    pressure: Optional[float] = None
    visibility: Optional[float] = None
    uv_index: Optional[float] = None
    is_day: bool

class HourlyForecastItem(BaseModel):
    time: str
    temperature: float
    feels_like: Optional[float] = None
    weather_code: int
    condition_description: str
    precipitation_probability: Optional[float] = None
    precipitation: Optional[float] = None
    wind_speed: Optional[float] = None
    wind_gusts: Optional[float] = None
    cloud_cover: Optional[float] = None
    uv_index: Optional[float] = None
    visibility: Optional[float] = None
    is_day: bool

class DailyForecastItem(BaseModel):
    date: str
    weather_code: int
    condition_description: str
    temperature_max: float
    temperature_min: float
    apparent_temperature_max: Optional[float] = None
    apparent_temperature_min: Optional[float] = None
    precipitation_sum: Optional[float] = None
    precipitation_probability_max: Optional[float] = None
    wind_speed_max: Optional[float] = None
    wind_direction_dominant: Optional[float] = None
    sunrise: str
    sunset: str
    uv_index_max: Optional[float] = None

class AirQualityDetails(BaseModel):
    pm25: Optional[float]
    aqi_pm25: Optional[float]
    pm10: Optional[float]
    nitrogen_dioxide: Optional[float]
    ozone: Optional[float]

class ComprehensiveWeatherResponse(BaseModel):
    latitude: float
    longitude: float
    elevation: float

    timezone: str

    current: CurrentWeatherDetails
    today_summary: DailyForecastItem

    hourly_forecast: List[HourlyForecastItem]
    daily_forecast: List[DailyForecastItem]

    air_quality: AirQualityDetails
