import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql://postgres:Hardik2005@localhost:5432/weatherdb"
    SECRET_KEY: str = "change-this-in-prod"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    NEWS_API_KEY: str = "e29d7f5a05238e4e5fed62658a2339f5" 
    CHAT_ENCRYPTION_KEY: str = "hX3h21wCz8DcqbD7h6YjWt6ddQbcRzDw_TfARSOZ2Rw="
    class Config:
        env_file = ".env"

settings = Settings()
