from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
import os
from backend.config import settings

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,       # Drops stale connections automatically
    pool_size=20,             # Persistent connections kept open
    max_overflow=40,          # Extra connections allowed under burst load
    pool_timeout=30,          # Seconds to wait before raising OperationalError
    pool_recycle=1800,        # Recycle connections every 30 min to avoid stale sockets
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()
