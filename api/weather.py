from fastapi import APIRouter, Depends, Body, HTTPException, status, BackgroundTasks, Request
from sqlalchemy.orm import Session
from backend.database import SessionLocal
from fastapi.security import OAuth2PasswordBearer
from backend.schemas.weather import (
    CurrentLocationUpdateRequest, CurrentWeatherDetails, UserLocationPreferencesResponse,
    SavedLocationItemWithWeather, SavedSlotsUpdateRequest, AllSavedLocationsWithWeatherResponse,
    AirQualityDetails, ComprehensiveWeatherResponse, DailyForecastItem, HourlyForecastItem
)
from backend.services.weather_services import get_comprehensive_weather_data
from backend.utils.security import decode_token
from backend.models.auth import User
from backend.models.weather import UserLocationPreferences
from backend.utils.converters import city_to_coordinates
import asyncio
from backend.utils.rate_limit import limiter

router = APIRouter(prefix="/weather", tags=["weather"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def _save_location_sync(user_id: int, lat: float, lon: float):
    """Background task — save user's location preference to DB without blocking."""
    db = SessionLocal()
    try:
        location_pref = db.query(UserLocationPreferences).filter(
            UserLocationPreferences.user_id == user_id
        ).first()
        if not location_pref:
            location_pref = UserLocationPreferences(
                user_id=user_id,
                current_latitude=lat,
                current_longitude=lon,
            )
            db.add(location_pref)
        else:
            location_pref.current_latitude = lat
            location_pref.current_longitude = lon
        db.commit()
    except Exception as e:
        print(f"Background location save error (non-critical): {e}")
    finally:
        db.close()


@router.post("/current-location", response_model=ComprehensiveWeatherResponse, status_code=status.HTTP_200_OK)
async def current_location(
    background_tasks: BackgroundTasks,
    currentLocation: CurrentLocationUpdateRequest,
    db: Session = Depends(get_db),
    token: str = Depends(oauth2_scheme),
):
    payload = decode_token(token)
    if payload is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired authentication token")

    user_id = payload.get("user_id")
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token")

    # ── Save location in background — does NOT block weather fetch ──
    background_tasks.add_task(
        _save_location_sync,
        user_id=user_id,
        lat=currentLocation.current_latitude,
        lon=currentLocation.current_longitude,
    )

    # ── Fetch weather immediately ───────────────────────────────────
    weather_data = await get_comprehensive_weather_data(
        lat=currentLocation.current_latitude,
        lon=currentLocation.current_longitude
    )

    if not weather_data:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to fetch weather data")

    return weather_data


@router.patch("/save-locations", response_model=UserLocationPreferencesResponse, status_code=status.HTTP_200_OK)
def saved_location(savedLocation: SavedSlotsUpdateRequest, db: Session = Depends(get_db), token: str = Depends(oauth2_scheme)):
    payload = decode_token(token)
    if payload is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired authentication token")
    user_id = payload.get("user_id")
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    location_pref = db.query(UserLocationPreferences).filter(UserLocationPreferences.user_id == user_id).first()

    if not location_pref:
        location_pref = UserLocationPreferences(user_id=user.id)
        db.add(location_pref)

    # Always overwrite all slots — null means "clear this slot"
    location_pref.slot1_name = savedLocation.slot1
    location_pref.slot2_name = savedLocation.slot2
    location_pref.slot3_name = savedLocation.slot3
    location_pref.slot4_name = savedLocation.slot4

    db.commit()
    db.refresh(location_pref)
    return location_pref

@router.get("/saved-locations",response_model=AllSavedLocationsWithWeatherResponse,status_code=status.HTTP_200_OK,)
@limiter.limit("30/minute")
async def get_saved_locations_weather(request: Request, db: Session = Depends(get_db), token: str = Depends(oauth2_scheme)):
    payload = decode_token(token)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
        )
    user_id = payload.get("user_id")

    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
        )
    location_pref = (
        db.query(UserLocationPreferences)
        .filter(UserLocationPreferences.user_id==user_id)
        .first()
    )

    if not location_pref:
        return {"locations": []}
    
    slot_names = [s for s in [location_pref.slot1_name, location_pref.slot2_name, location_pref.slot3_name, location_pref.slot4_name] if s]
    
    if not slot_names:
        return {"locations": []}

    async def _fetch_city_weather(city: str):
        """Helper task for parallel execution."""
        try:
            lat, lon = await city_to_coordinates(city)
            weather_data = await get_comprehensive_weather_data(lat=lat, lon=lon)
            if weather_data:
                return {
                    "name": city,
                    "latitude": lat,
                    "longitude": lon,
                    "current_weather_data": weather_data,
                }
        except Exception as e:
            print(f"Error fetching parallel weather for {city}: {e}")
        return None

    # ── 🚀 PARALLEL FETCHING: Launch all 4 cities at once ────────────────
    tasks = [_fetch_city_weather(city) for city in slot_names]
    results = await asyncio.gather(*tasks)
    
    # Filter out any failed None results
    locations_with_weather = [r for r in results if r]
    
    return {
        "locations": locations_with_weather
    }

