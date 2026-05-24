from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from backend.database import Base
from datetime import datetime,UTC

class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    alert_type = Column(String, nullable=False)  # temperature_high, temperature_low, rain, wind, aqi_high
    threshold = Column(Float, nullable=False)
    name = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True)
    
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    last_triggered = Column(DateTime(timezone=True), nullable=True)
    
    user = relationship("User", back_populates="alerts")


class AlertLog(Base):
    __tablename__ = "alert_logs"

    id = Column(Integer, primary_key=True, index=True)
    alert_id = Column(Integer, ForeignKey("alerts.id"), nullable=False, index=True)
    
    triggered_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    current_value = Column(Float, nullable=False)
    threshold = Column(Float, nullable=False)
    location_lat = Column(Float, nullable=True)
    location_lon = Column(Float, nullable=True)
    message = Column(String(500), nullable=True)