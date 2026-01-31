from sqlalchemy import Column,Integer,String
from backend.database import Base
from sqlalchemy.orm import relationship

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)

    location = relationship(
        "CurrentLocationWeather",
        back_populates="user",
        uselist=False
    )

    save_location = relationship(
        "SaveLocationWeather",
        back_populates="user",
        uselist=False
    )
