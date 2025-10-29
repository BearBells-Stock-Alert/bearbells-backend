# app/crud/alerts.py
"""
CRUD operations for alerts
"""

from sqlalchemy.orm import Session
from typing import List, Optional
from app import models, schemas


def get_user_alerts(db: Session, user_id: int, enabled_only: bool = True) -> List[models.Alert]:
    """Get all alerts for a user"""
    query = db.query(models.Alert).filter(models.Alert.user_id == user_id)
    
    if enabled_only:
        query = query.filter(models.Alert.enabled == True)
    
    return query.all()


def get_alert_by_id(db: Session, alert_id: int, user_id: int) -> Optional[models.Alert]:
    """Get specific alert with permission check"""
    return db.query(models.Alert).filter(
        models.Alert.id == alert_id,
        models.Alert.user_id == user_id
    ).first()


def create_alert(db: Session, alert_in: schemas.AlertCreate, user_id: int) -> models.Alert:
    """Create a new alert"""
    alert = models.Alert(
        user_id=user_id,
        stock_id=alert_in.stock_id,
        portfolio_item_id=alert_in.portfolio_item_id,
        alert_type=alert_in.alert_type,
        threshold=alert_in.threshold,
        comparison=alert_in.comparison or "gte",
        enabled=alert_in.enabled if alert_in.enabled is not None else True
    )
    
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


def update_alert(db: Session, alert_id: int, user_id: int, alert_update: schemas.AlertUpdate) -> Optional[models.Alert]:
    """Update an alert"""
    alert = get_alert_by_id(db, alert_id, user_id)
    
    if not alert:
        return None
    
    # Update only provided fields
    if alert_update.threshold is not None:
        alert.threshold = alert_update.threshold
    if alert_update.comparison is not None:
        alert.comparison = alert_update.comparison
    if alert_update.enabled is not None:
        alert.enabled = alert_update.enabled
    
    db.commit()
    db.refresh(alert)
    return alert


def delete_alert(db: Session, alert_id: int, user_id: int) -> bool:
    """Delete an alert"""
    alert = get_alert_by_id(db, alert_id, user_id)
    
    if not alert:
        return False
    
    db.delete(alert)
    db.commit()
    return True