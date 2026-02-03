from fastapi import APIRouter,Depends,Body,HTTPException,status
from sqlalchemy.orm import Session
from backend.database import SessionLocal
from fastapi.security import OAuth2PasswordBearer
from backend.schemas.weather import CurrentLocationUpdateRequest,CurrentWeatherDetails,UserLocationPreferencesResponse,SavedLocationItemWithWeather,SavedSlotsUpdateRequest,AllSavedLocationsWithWeatherResponse,AirQualityDetails,ComprehensiveWeatherResponse,DailyForecastItem,HourlyForecastItem
from backend.services.weather_services import get_comprehensive_weather_data
from backend.utils.security import decode_token
from backend.models.auth import User
from backend.models.weather import UserLocationPreferences

router = APIRouter(prefix="/weather", tags=["weather"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

@router.post("/current-location",response_model=ComprehensiveWeatherResponse,status_code=status.HTTP_200_OK,)
async def current_location(currentLocation:CurrentLocationUpdateRequest,db:Session=Depends(get_db),token: str = Depends(oauth2_scheme),):
    payload = decode_token(token)
    user_id = payload.get("user_id")

    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
        )
    
    user = db.query(User).filter(User.id==user_id).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    location_pref = (
        db.query(UserLocationPreferences).filter(UserLocationPreferences.user_id == user.id).first()
    )

    if not location_pref:
        location_pref = UserLocationPreferences(
            user_id=user.id,
            current_latitude=currentLocation.current_latitude,
            current_longitude=currentLocation.current_longitude,
        )
        db.add(location_pref)
    else:
        location_pref.current_latitude = currentLocation.current_latitude
        location_pref.current_longitude = currentLocation.current_longitude

    db.commit()

    
    weather_data = await get_comprehensive_weather_data(
        lat=currentLocation.current_latitude,
        lon=currentLocation.current_longitude,
    )

    if not weather_data:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to fetch weather data",
        )

    return weather_data

@router.patch("/save-location",response_model=UserLocationPreferencesResponse,status_code=status.HTTP_200_OK)
def saved_location(savedLocation:SavedSlotsUpdateRequest,db:Session=Depends(get_db),token: str = Depends(oauth2_scheme)):
    payload = decode_token(token)
    user_id = payload.get("user_id")

    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
        )
    
    user = db.query(User).filter(User.id==user_id).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    
    location_pref = (db.query(UserLocationPreferences).filter(UserLocationPreferences.user_id==user_id).first())

    if not location_pref:
        location_pref = UserLocationPreferences(
            user_id=user.id,
            slot1_name=savedLocation.slot1,
            slot2_name=savedLocation.slot2,
            slot3_name=savedLocation.slot3,
            slot4_name=savedLocation.slot4,
        )
        db.add(location_pref)
    else:
        if savedLocation.slot1 is not None:
            location_pref.slot1_name = savedLocation.slot1
        if savedLocation.slot2 is not None:
            location_pref.slot2_name = savedLocation.slot2
        if savedLocation.slot3 is not None:
            location_pref.slot3_name = savedLocation.slot3
        if savedLocation.slot4 is not None:
            location_pref.slot4_name = savedLocation.slot4

    db.commit()
    db.refresh(location_pref)

    return location_pref

