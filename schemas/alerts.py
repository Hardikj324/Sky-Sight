from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class AlertCreate(BaseModel):
    alert_type: str
    threshold: float
    name: Optional[str] = None

class AlertUpdate(BaseModel):
    name: Optional[str] = None
    threshold: Optional[float] = None
    is_active: Optional[bool] = None

class AlertResponse(BaseModel):
    id: int
    alert_type: str
    threshold: float
    name: Optional[str]
    is_active: bool
    created_at: datetime
    last_triggered: Optional[datetime]

    class Config:
        from_attributes = True

class AlertLogResponse(BaseModel):
    id: int
    alert_id: int
    triggered_at: datetime
    current_value: float
    threshold: float
    location_lat: Optional[float]
    location_lon: Optional[float]
    message: Optional[str]

    class Config:
        from_attributes = True

class UserAlertsResponse(BaseModel):
    alerts: List[AlertResponse]
    total: int