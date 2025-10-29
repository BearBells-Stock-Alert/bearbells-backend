# app/tasks/alert_checker.py
"""
Background task for checking and triggering stock price alerts.
Runs independently from price updates to ensure timely notifications.
"""

import logging
from datetime import datetime
from sqlalchemy.orm import Session
from typing import Dict

from app.database import SessionLocal
from app.services.notification_service import check_and_trigger_alerts

logger = logging.getLogger("alert_checker")


def check_alerts_sync():
    """
    Synchronous wrapper for alert checking.
    Called by APScheduler on a regular interval.
    
    This function:
    1. Gets database session
    2. Calls notification service to check all alerts
    3. Logs results
    4. Closes database session
    """
    logger.info("🔔 STARTING ALERT CHECK CYCLE")
    
    db = SessionLocal()
    try:
        # Call the existing notification service function
        stats = check_and_trigger_alerts(db)
        
        # Log detailed results
        logger.info(
            f"✅ Alert check complete: "
            f"Checked {stats['checked']} alerts, "
            f"Triggered {stats['triggered']} notifications, "
            f"Errors: {stats['errors']}"
        )
        
        # Log triggered alerts for debugging
        if stats['triggered'] > 0:
            logger.info(f"🎯 {stats['triggered']} alerts were triggered this cycle")
        
        return stats
        
    except Exception as e:
        logger.error(f"💥 Alert check failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return {"checked": 0, "triggered": 0, "errors": 1}
        
    finally:
        db.close()
        logger.debug("✅ Database session closed")


def get_alert_check_status() -> Dict:
    """
    Get current status of alert checking system.
    Useful for monitoring and debugging.
    
    Returns:
        Dict: Alert system statistics
    """
    db = SessionLocal()
    try:
        from app.models import Alert, AlertTriggerLog
        from datetime import timedelta
        
        # Count active alerts
        total_alerts = db.query(Alert).filter(Alert.enabled == True).count()
        
        # Count recently triggered alerts (last hour)
        one_hour_ago = datetime.utcnow() - timedelta(hours=1)
        recent_triggers = db.query(AlertTriggerLog).filter(
            AlertTriggerLog.triggered_at > one_hour_ago
        ).count()
        
        # Count alerts by type
        alert_types = {}
        from sqlalchemy import func
        type_counts = db.query(
            Alert.alert_type, 
            func.count(Alert.id)
        ).filter(
            Alert.enabled == True
        ).group_by(Alert.alert_type).all()
        
        for alert_type, count in type_counts:
            alert_types[alert_type] = count
        
        return {
            "total_active_alerts": total_alerts,
            "recent_triggers_1h": recent_triggers,
            "alerts_by_type": alert_types,
            "last_check": datetime.utcnow().isoformat(),
            "status": "operational"
        }
        
    except Exception as e:
        logger.error(f"💥 Error getting alert status: {e}")
        return {
            "status": "error",
            "error": str(e)
        }
    finally:
        db.close()


def test_alert_system():
    """
    Test function to verify alert checking works.
    Useful for development and debugging.
    """
    logger.info("🧪 TESTING ALERT SYSTEM")
    
    try:
        stats = check_alerts_sync()
        
        logger.info("🎯 TEST RESULTS:")
        logger.info(f"   ✅ Alerts checked: {stats['checked']}")
        logger.info(f"   ✅ Alerts triggered: {stats['triggered']}")
        logger.info(f"   ✅ Errors: {stats['errors']}")
        
        if stats['checked'] > 0:
            success_rate = ((stats['checked'] - stats['errors']) / stats['checked']) * 100
            logger.info(f"📊 SUCCESS RATE: {success_rate:.1f}%")
        
        return stats
        
    except Exception as e:
        logger.error(f"💥 Test failed: {e}")
        return None


if __name__ == "__main__":
    # Manual test
    test_alert_system()