from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordBearer
from backend.database import SessionLocal
from backend.schemas.alerts import AlertCreate, AlertUpdate, AlertResponse, UserAlertsResponse, AlertLogResponse
from backend.services.alert_services import (
    create_alert,
    get_user_alerts,
    get_alert_by_id,
    update_alert,
    delete_alert,
    toggle_alert,
    get_alert_logs,
)
from backend.utils.security import decode_token
from backend.models.auth import User
from typing import List

router = APIRouter(prefix="/alerts", tags=["alerts"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

def get_current_user_id(token: str = Depends(oauth2_scheme)) -> int:
    """Extract user_id from token without hitting the database."""
    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )

    user_id = payload.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )

    return int(user_id)

# Create alert
@router.post("", response_model=AlertResponse, status_code=status.HTTP_201_CREATED)
def create_new_alert(
    alert_data: AlertCreate,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user_id)
):
    """Create a new weather alert"""
    alert = create_alert(db, current_user_id, alert_data)
    return alert

# Get all user alerts
@router.get("", response_model=UserAlertsResponse)
def get_user_all_alerts(
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user_id)
):
    """Get all alerts for current user"""
    alerts = get_user_alerts(db, current_user_id)
    return {
        "alerts": alerts,
        "total": len(alerts)
    }

# Get specific alert
@router.get("/{alert_id}", response_model=AlertResponse)
def get_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user_id)
):
    """Get specific alert by ID"""
    alert = get_alert_by_id(db, alert_id, current_user_id)
    return alert

# Update alert
@router.patch("/{alert_id}", response_model=AlertResponse)
def update_user_alert(
    alert_id: int,
    alert_data: AlertUpdate,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user_id)
):
    """Update an alert"""
    alert = update_alert(db, alert_id, current_user_id, alert_data)
    return alert

# Delete alert
@router.delete("/{alert_id}")
def delete_user_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user_id)
):
    """Delete an alert"""
    result = delete_alert(db, alert_id, current_user_id)
    return result

# Toggle alert
@router.patch("/{alert_id}/toggle", response_model=AlertResponse)
def toggle_user_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user_id)
):
    """Toggle alert active/inactive status"""
    alert = toggle_alert(db, alert_id, current_user_id)
    return alert

# Get alert logs
@router.get("/{alert_id}/logs", response_model=List[AlertLogResponse])
def get_alert_trigger_logs(
    alert_id: int,
    limit: int = 10,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user_id)
):
    """Get logs for when this alert was triggered"""
    logs = get_alert_logs(db, alert_id, current_user_id, limit)
    return logs