# app/routers/alert_router.py
"""
REST API endpoints for managing stock alerts and viewing alert history
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta

from app import models, schemas, database
from app.services.notification_service import check_and_trigger_alerts
from app.services.notification_service import TelegramService, AlertDispatcher 
from app.crud import alerts as alerts_crud

logger_module = __import__('logging').getLogger("alert_router")
router = APIRouter(prefix="/alerts", tags=["Alerts"])


# ============================================================================
# CRUD OPERATIONS FOR ALERTS
# ============================================================================

@router.post("/", response_model=schemas.AlertOut)
def create_alert(
    alert_in: schemas.AlertCreate,
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """
    Create a new alert for a stock.
    
    Alert Types:
    - "target": Alert when stock reaches/exceeds threshold (gte)
    - "stop_loss": Alert when stock falls to/below threshold (lte)
    - "percent_change": Alert on X% change from current price
    - "52w_high": Alert at 52-week high
    - "52w_low": Alert at 52-week low
    
    Example Request:
    {
        "stock_id": 1,
        "alert_type": "target",
        "threshold": 2500.0,
        "comparison": "gte",
        "enabled": true
    }
    """
    try:
        # Verify user exists
        user = db.query(models.User).filter(models.User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Verify stock exists if stock_id provided
        if alert_in.stock_id:
            stock = db.query(models.Stock).filter(models.Stock.id == alert_in.stock_id).first()
            if not stock:
                raise HTTPException(status_code=404, detail="Stock not found")
        
        # Create alert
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
        
        logger_module.info(f"✅ Alert created: {alert.id} for user {user_id}")
        return alert
    
    except HTTPException:
        raise
    except Exception as e:
        logger_module.error(f"❌ Error creating alert: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/", response_model=List[schemas.AlertOut])
def get_user_alerts(
    user_id: int = Query(..., description="User ID"),
    enabled_only: bool = Query(True, description="Only return enabled alerts"),
    db: Session = Depends(database.get_db)
):
    """
    Get all alerts for a user.
    
    Query Parameters:
    - user_id: User ID (required)
    - enabled_only: Only show enabled alerts (default: true)
    """
    try:
        query = db.query(models.Alert).filter(models.Alert.user_id == user_id)
        
        if enabled_only:
            query = query.filter(models.Alert.enabled == True)
        
        alerts = query.all()
        return alerts
    
    except Exception as e:
        logger_module.error(f"❌ Error fetching alerts: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/{alert_id}", response_model=schemas.AlertOut)
def get_alert(
    alert_id: int,
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """
    Get a specific alert (with permission check)
    """
    alert = db.query(models.Alert).filter(
        models.Alert.id == alert_id,
        models.Alert.user_id == user_id
    ).first()
    
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    
    return alert


@router.patch("/{alert_id}", response_model=schemas.AlertOut)
def update_alert(
    alert_id: int,
    alert_update: schemas.AlertUpdate,
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """
    Update an alert (threshold, comparison, enabled status)
    
    Example Request:
    {
        "threshold": 2600.0,
        "enabled": false
    }
    """
    try:
        alert = db.query(models.Alert).filter(
            models.Alert.id == alert_id,
            models.Alert.user_id == user_id
        ).first()
        
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")
        
        # Update only provided fields
        if alert_update.threshold is not None:
            alert.threshold = alert_update.threshold
        if alert_update.comparison is not None:
            alert.comparison = alert_update.comparison
        if alert_update.enabled is not None:
            alert.enabled = alert_update.enabled
        
        db.commit()
        db.refresh(alert)
        
        logger_module.info(f"✅ Alert {alert_id} updated")
        return alert
    
    except HTTPException:
        raise
    except Exception as e:
        logger_module.error(f"❌ Error updating alert: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.delete("/{alert_id}")
def delete_alert(
    alert_id: int,
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """
    Delete an alert (hard delete)
    """
    alert = db.query(models.Alert).filter(
        models.Alert.id == alert_id,
        models.Alert.user_id == user_id
    ).first()
    
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    
    db.delete(alert)
    db.commit()
    
    logger_module.info(f"✅ Alert {alert_id} deleted")
    return {"message": "Alert deleted successfully"}


# ============================================================================
# ALERT TRIGGER HISTORY
# ============================================================================

@router.get("/triggers/history")
def get_alert_trigger_history(
    user_id: int = Query(..., description="User ID"),
    alert_id: Optional[int] = Query(None, description="Filter by alert ID"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(database.get_db)
):
    """
    Get history of alert triggers for user.
    
    This shows when alerts were triggered in the past.
    
    Query Parameters:
    - user_id: User ID (required)
    - alert_id: Optional filter by specific alert
    - limit: Number of records (default: 50, max: 500)
    - offset: Pagination offset
    """
    try:
        # Get user's alerts
        user_alerts = db.query(models.Alert.id).filter(
            models.Alert.user_id == user_id
        ).all()
        
        alert_ids = [a.id for a in user_alerts]
        
        if not alert_ids:
            return {"history": [], "total": 0}
        
        # Query trigger logs
        query = db.query(models.AlertTriggerLog).filter(
            models.AlertTriggerLog.alert_id.in_(alert_ids)
        )
        
        if alert_id:
            query = query.filter(models.AlertTriggerLog.alert_id == alert_id)
        
        # Get total count
        total = query.count()
        
        # Get paginated results
        triggers = query.order_by(
            models.AlertTriggerLog.triggered_at.desc()
        ).limit(limit).offset(offset).all()
        
        return {
            "history": [
                {
                    "id": t.id,
                    "alert_id": t.alert_id,
                    "price_at_trigger": t.price_at_trigger,
                    "triggered_at": t.triggered_at
                }
                for t in triggers
            ],
            "total": total,
            "limit": limit,
            "offset": offset
        }
    
    except Exception as e:
        logger_module.error(f"❌ Error fetching trigger history: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# ============================================================================
# NOTIFICATION PREFERENCES
# ============================================================================

@router.post("/preferences/")
def set_notification_preferences(
    user_id: int = Query(..., description="User ID"),
    preferences_in: Optional[schemas.NotificationPreferenceCreate] = None,
    db: Session = Depends(database.get_db)
):
    """
    Create or update notification preferences for user.
    
    Example Request:
    {
        "email_enabled": true,
        "telegram_enabled": true,
        "percent_threshold": 2.0
    }
    """
    try:
        # Verify user exists
        user = db.query(models.User).filter(models.User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Get or create preferences
        prefs = db.query(models.NotificationPreference).filter(
            models.NotificationPreference.user_id == user_id
        ).first()
        
        if not prefs:
            prefs = models.NotificationPreference(user_id=user_id)
        
        # Update fields
        if preferences_in:
            if preferences_in.email_enabled is not None:
                prefs.email_enabled = preferences_in.email_enabled
            if preferences_in.telegram_enabled is not None:
                prefs.telegram_enabled = preferences_in.telegram_enabled
            if preferences_in.percent_threshold is not None:
                prefs.percent_threshold = preferences_in.percent_threshold
        
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
        
        logger_module.info(f"✅ Notification preferences updated for user {user_id}")
        return prefs
    
    except HTTPException:
        raise
    except Exception as e:
        logger_module.error(f"❌ Error updating preferences: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/preferences/")
def get_notification_preferences(
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """
    Get notification preferences for user
    """
    prefs = db.query(models.NotificationPreference).filter(
        models.NotificationPreference.user_id == user_id
    ).first()
    
    if not prefs:
        # Return defaults
        return {
            "email_enabled": True,
            "telegram_enabled": False,
            "percent_threshold": 2.0
        }
    
    return prefs


# ============================================================================
# MANUAL TRIGGER & TESTING
# ============================================================================

@router.post("/check-all")
def manually_check_alerts(
    db: Session = Depends(database.get_db)
):
    """
    Manually trigger alert checking (admin endpoint).
    
    This checks all enabled alerts against current stock prices
    and sends notifications if thresholds are met.
    
    Use during testing or for immediate alert processing.
    """
    try:
        stats = check_and_trigger_alerts(db)
        return {
            "status": "success",
            "stats": stats,
            "message": f"Checked {stats['checked']} alerts, triggered {stats['triggered']}"
        }
    except Exception as e:
        logger_module.error(f"❌ Error checking alerts: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/test-notification/{alert_id}")
def test_alert_notification(
    alert_id: int,
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """
    Send a test notification for an alert (for testing purposes)
    """
    try:
        alert = db.query(models.Alert).filter(
            models.Alert.id == alert_id,
            models.Alert.user_id == user_id
        ).first()
        
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")
        
        if not alert.stock:
            raise HTTPException(status_code=400, detail="Alert stock not found")
        
        # Trigger notification
        from app.services.notification_service import AlertDispatcher
        dispatcher = AlertDispatcher(db)
        
        test_price = alert.stock.last_price or alert.threshold
        success = dispatcher.trigger_alert(alert, alert.stock, test_price)
        
        return {
            "status": "success" if success else "failed",
            "message": f"Test notification {'sent' if success else 'failed'}"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger_module.error(f"❌ Error sending test notification: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")
    
@router.post("/preferences/", response_model=schemas.NotificationPreferenceOut)
def create_or_update_preferences(
    preferences_in: schemas.NotificationPreferenceCreate,
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """
    Create or update user's notification preferences.
    
    Example Request:
    {
        "email_enabled": true,
        "telegram_enabled": false,
        "percent_threshold": 2.0
    }
    """
    try:
        # Verify user exists
        user = db.query(models.User).filter(models.User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Check if preferences already exist
        existing_prefs = db.query(models.NotificationPreference).filter(
            models.NotificationPreference.user_id == user_id
        ).first()
        
        if existing_prefs:
            # Update existing preferences
            if preferences_in.email_enabled is not None:
                existing_prefs.email_enabled = preferences_in.email_enabled
            if preferences_in.telegram_enabled is not None:
                existing_prefs.telegram_enabled = preferences_in.telegram_enabled
            if preferences_in.percent_threshold is not None:
                existing_prefs.percent_threshold = preferences_in.percent_threshold
            
            existing_prefs.updated_at = datetime.utcnow()
            prefs = existing_prefs
        else:
            # Create new preferences
            prefs = models.NotificationPreference(
                user_id=user_id,
                email_enabled=preferences_in.email_enabled or True,
                telegram_enabled=preferences_in.telegram_enabled or False,
                percent_threshold=preferences_in.percent_threshold or 2.0
            )
            db.add(prefs)
        
        db.commit()
        db.refresh(prefs)
        
        logger_module.info(f"✅ Notification preferences updated for user {user_id}")
        return prefs
    
    except HTTPException:
        raise
    except Exception as e:
        logger_module.error(f"❌ Error updating preferences: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/preferences/", response_model=schemas.NotificationPreferenceOut)
def get_notification_preferences(
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """
    Get user's notification preferences.
    
    Returns default values if no preferences set.
    """
    try:
        prefs = db.query(models.NotificationPreference).filter(
            models.NotificationPreference.user_id == user_id
        ).first()
        
        if not prefs:
            # Return default preferences
            return schemas.NotificationPreferenceOut(
                id=0,
                user_id=user_id,
                email_enabled=True,
                telegram_enabled=False,
                percent_threshold=2.0,
                created_at=datetime.utcnow()
            )
        
        return prefs
    
    except Exception as e:
        logger_module.error(f"❌ Error fetching preferences: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.delete("/preferences/")
def delete_notification_preferences(
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """
    Delete user's notification preferences (reset to defaults).
    """
    prefs = db.query(models.NotificationPreference).filter(
        models.NotificationPreference.user_id == user_id
    ).first()
    
    if prefs:
        db.delete(prefs)
        db.commit()
        logger_module.info(f"✅ Notification preferences deleted for user {user_id}")
    
    return {"message": "Preferences reset to defaults"}


# ============================================================================
# TEST NOTIFICATION ENDPOINT
# ============================================================================

@router.get("/test-notification/{alert_id}")
def test_alert_notification(
    alert_id: int,
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """
    Send a test notification for an alert.
    
    Creates a mock alert trigger to test email and Telegram delivery.
    """
    try:
        alert = db.query(models.Alert).filter(
            models.Alert.id == alert_id,
            models.Alert.user_id == user_id
        ).first()
        
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")
        
        if not alert.stock:
            raise HTTPException(status_code=400, detail="Alert stock not found")
        
        # Get current price or use threshold for test
        test_price = alert.stock.last_price or alert.threshold
        test_price = test_price * 1.01  # Slightly above threshold for realistic test
        
        # Trigger notification using the dispatcher
        from app.services.notification_service import AlertDispatcher
        dispatcher = AlertDispatcher(db)
        
        success = dispatcher.trigger_alert(alert, alert.stock, test_price)
        
        if success:
            logger_module.info(f"✅ Test notification sent for alert {alert_id}")
            return {
                "status": "success",
                "message": "Test notification sent successfully",
                "alert_id": alert_id,
                "stock": alert.stock.symbol,
                "test_price": test_price,
                "channels": ["email", "telegram"]  # Based on user preferences
            }
        else:
            logger_module.error(f"❌ Test notification failed for alert {alert_id}")
            return {
                "status": "error", 
                "message": "Failed to send test notification",
                "alert_id": alert_id
            }
    
    except HTTPException:
        raise
    except Exception as e:
        logger_module.error(f"❌ Error sending test notification: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.post("/test-telegram")
def test_telegram_notification(
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """
    Send a test Telegram message to user's linked account.
    """
    try:
        # Check if user has Telegram linked
        telegram_account = db.query(models.TelegramAccount).filter(
            models.TelegramAccount.user_id == user_id,
            models.TelegramAccount.is_verified == True
        ).first()
        
        if not telegram_account:
            raise HTTPException(status_code=404, detail="No verified Telegram account linked")
        
        # Send test message
        from app.services.notification_service import TelegramService
        telegram_service = TelegramService()
        
        test_message = """
*🧪 Test Notification - BearBells*

This is a test message to verify your Telegram account is properly linked.

✅ If you're receiving this, your Telegram notifications are working perfectly!

You'll receive alerts for:
• 🎯 Target prices reached
• 🛑 Stop-loss triggers  
• 📊 Portfolio updates
• ⚠️ Price movements

Happy investing! 📈
        """.strip()
        
        success = telegram_service.send_alert_message(telegram_account.chat_id, test_message)
        
        if success:
            return {
                "status": "success",
                "message": "Test Telegram message sent successfully",
                "chat_id": telegram_account.chat_id
            }
        else:
            return {
                "status": "error",
                "message": "Failed to send Telegram message"
            }
    
    except HTTPException:
        raise
    except Exception as e:
        logger_module.error(f"❌ Error sending test Telegram: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")
    
# Add this to your alert_router.py

@router.post("/test-email")
def test_email_notification(
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """Test email notification for a user"""
    try:
        user = db.query(models.User).filter(models.User.id == user_id).first()
        if not user or not user.email:
            raise HTTPException(status_code=404, detail="User or email not found")
        
        from app.services.notification_service import GmailService
        gmail = GmailService()
        
        test_subject = "🧪 BearBells - Email Test"
        test_body = """
        <html>
            <body style="font-family: Arial, sans-serif;">
                <h2 style="color: #2c3e50;">✅ Email Test Successful!</h2>
                <p>This is a test email from BearBells.</p>
                <p>Your email notifications are working correctly!</p>
                <div style="background-color: #ecf0f1; padding: 15px; border-radius: 5px;">
                    <p><strong>User:</strong> {user_email}</p>
                    <p><strong>Time:</strong> {time}</p>
                    <p><strong>Status:</strong> ✅ Operational</p>
                </div>
            </body>
        </html>
        """.format(
            user_email=user.email,
            time=datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        )
        
        success = gmail.send_alert_email(user.email, test_subject, test_body)
        
        return {
            "status": "success" if success else "error",
            "message": "Test email sent successfully" if success else "Failed to send test email",
            "email": user.email
        }
        
    except Exception as e:
        logger_module.error(f"❌ Error sending test email: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")
    
@router.post("/check-all")
def manually_check_alerts(
    db: Session = Depends(database.get_db)
):
    """
    Manually trigger alert checking with cooldown logic.
    
    Enhanced with 4-hour cooldown to prevent spam.
    """
    try:
        from app.services.notification_service import check_and_trigger_alerts_with_cooldown
        stats = check_and_trigger_alerts_with_cooldown(db)
        
        return {
            "status": "success",
            "stats": stats,
            "cooldown_info": {
                "period_hours": 4,
                "description": "Alerts won't retrigger for 4 hours after sending"
            },
            "message": f"Checked {stats['checked']} alerts, triggered {stats['triggered']}, skipped {stats['skipped_cooldown']} due to cooldown"
        }
    except Exception as e:
        logger_module.error(f"❌ Error checking alerts: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")
    
@router.get("/cooldown-status/{alert_id}")
def get_alert_cooldown_status(
    alert_id: int,
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """Check cooldown status for a specific alert"""
    alert = db.query(models.Alert).filter(
        models.Alert.id == alert_id,
        models.Alert.user_id == user_id
    ).first()
    
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    
    cooldown_info = {
        "alert_id": alert.id,
        "last_triggered_at": alert.last_triggered_at,
        "cooldown_period_hours": 4,
        "can_trigger_now": True
    }
    
    if alert.last_triggered_at:
        time_since_trigger = datetime.utcnow() - alert.last_triggered_at
        cooldown_remaining = timedelta(hours=4) - time_since_trigger
        
        if cooldown_remaining.total_seconds() > 0:
            cooldown_info["can_trigger_now"] = False
            cooldown_info["cooldown_remaining_minutes"] = int(cooldown_remaining.total_seconds() / 60)
            cooldown_info["cooldown_remaining_human"] = f"{int(cooldown_remaining.total_seconds() / 3600)}h {int((cooldown_remaining.total_seconds() % 3600) / 60)}m"
        else:
            cooldown_info["cooldown_remaining_minutes"] = 0
            cooldown_info["cooldown_remaining_human"] = "Ready to trigger"
    
    return cooldown_info