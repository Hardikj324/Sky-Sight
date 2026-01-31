from sqlalchemy import Column,Integer,String,ForeignKey,Float
from backend.database import Base
from sqlalchemy.orm import relationship
from .auth import User

class CurrentLocationWeather(Base):
    __tablename__ = "current_weather"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column( Integer, ForeignKey("users.id"), unique=True)

    current_latitude = Column(Float,index=True, nullable=False,default=28.6139)
    current_longitude = Column(Float,index=True,default=77.2090)
    
    user = relationship("User", back_populates="location")
    
class SaveLocationWeather(Base):
    __tablename__ = "save_weather"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True)

    save_location_1 = Column(String, nullable=True)
    save_location_2 = Column(String, nullable=True)
    save_location_3 = Column(String, nullable=True)
    save_location_4 = Column(String, nullable=True)

    user = relationship("User", back_populates="save_location")
