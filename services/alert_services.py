from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from backend.models.alerts import Alert, AlertLog
from backend.models.auth import User
from backend.schemas.alerts import AlertCreate, AlertUpdate, AlertResponse
from datetime import datetime,UTC
from typing import List

def create_alert(db: Session, user_id: int, alert_data: AlertCreate):
    """Create a new alert for user"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Validate alert type
    valid_types = ["temperature_high", "temperature_low", "rain", "high_wind", "aqi_high"]
    if alert_data.alert_type not in valid_types:
        raise HTTPException(status_code=400, detail="Invalid alert type")

    new_alert = Alert(
        user_id=user_id,
        alert_type=alert_data.alert_type,
        threshold=alert_data.threshold,
        name=alert_data.name,
        is_active=True,
    )

    db.add(new_alert)
    db.commit()
    db.refresh(new_alert)
    return new_alert

def get_user_alerts(db: Session, user_id: int) -> List[Alert]:
    """Get all alerts for a user"""
    return db.query(Alert).filter(Alert.user_id == user_id).all()

def get_alert_by_id(db: Session, alert_id: int, user_id: int):
    """Get specific alert by ID"""
    alert = db.query(Alert).filter(
        Alert.id == alert_id,
        Alert.user_id == user_id
    ).first()

    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    return alert

def update_alert(db: Session, alert_id: int, user_id: int, alert_data: AlertUpdate):
    """Update an alert"""
    alert = get_alert_by_id(db, alert_id, user_id)

    if alert_data.name is not None:
        alert.name = alert_data.name
    if alert_data.threshold is not None:
        alert.threshold = alert_data.threshold
    if alert_data.is_active is not None:
        alert.is_active = alert_data.is_active

    db.commit()
    db.refresh(alert)
    return alert

def delete_alert(db: Session, alert_id: int, user_id: int):
    """Delete an alert"""
    alert = get_alert_by_id(db, alert_id, user_id)
    db.delete(alert)
    db.commit()
    return {"detail": "Alert deleted successfully"}

def toggle_alert(db: Session, alert_id: int, user_id: int):
    """Toggle alert active status"""
    alert = get_alert_by_id(db, alert_id, user_id)
    alert.is_active = not alert.is_active
    db.commit()
    db.refresh(alert)
    return alert

def log_alert_trigger(db: Session, alert_id: int, current_value: float, 
                     threshold: float, location_lat: float = None, 
                     location_lon: float = None, message: str = None):
    """Log when an alert is triggered"""
    alert_log = AlertLog(
        alert_id=alert_id,
        current_value=current_value,
        threshold=threshold,
        location_lat=location_lat,
        location_lon=location_lon,
        message=message,
        triggered_at=datetime.now(UTC),
    )

    db.add(alert_log)
    db.commit()
    db.refresh(alert_log)
    return alert_log

def get_alert_logs(db: Session, alert_id: int, user_id: int, limit: int = 10):
    """Get logs for specific alert"""
    alert = get_alert_by_id(db, alert_id, user_id)

    logs = db.query(AlertLog).filter(
        AlertLog.alert_id == alert_id
    ).order_by(AlertLog.triggered_at.desc()).limit(limit).all()

    return logs