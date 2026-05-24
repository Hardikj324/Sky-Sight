# backend/app/models/location.py

from sqlalchemy import Column, Integer, String, Float, ForeignKey
from sqlalchemy.orm import relationship
from backend.database import Base 

class UserLocationPreferences(Base): 
    __tablename__ = "user_location_preferences" 

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False, index=True) 

    
    current_latitude = Column(Float, nullable=True, default=None)  
    current_longitude = Column(Float, nullable=True, default=None) 

    
    slot1_name = Column(String(100), nullable=True)
    slot2_name = Column(String(100), nullable=True)
    slot3_name = Column(String(100), nullable=True)
    slot4_name = Column(String(100), nullable=True)

 
    owner = relationship("User", back_populates="location_preferences") 