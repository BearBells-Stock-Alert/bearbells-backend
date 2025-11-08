# app/tasks/alert_checker.py
"""
Background task for checking and triggering stock price alerts.
Runs independently from price updates to ensure timely notifications.
"""

import logging
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from typing import Dict, List
from sqlalchemy import func

from app.database import SessionLocal
from app.services.notification_service import ALERT_COOLDOWN_HOURS, check_and_trigger_alerts_with_cooldown  # ✅ Updated import
from app import models

logger = logging.getLogger("alert_checker")


def check_alerts_sync():
    """
    Synchronous wrapper for alert checking with cooldown logic.
    Called by APScheduler on a regular interval.
    
    Enhanced with 4-hour cooldown to prevent alert spam.
    """
    logger.info("🔔 STARTING ALERT CHECK CYCLE (with cooldown)")
    
    db = SessionLocal()
    try:
        # Call the enhanced notification service function with cooldown
        stats = check_and_trigger_alerts_with_cooldown(db)
        
        # Log detailed results with cooldown info
        logger.info(
            f"✅ Alert check with cooldown complete: "
            f"Checked {stats['checked']} alerts, "
            f"Triggered {stats['triggered']} notifications, "
            f"Skipped {stats['skipped_cooldown']} due to cooldown, "
            f"Errors: {stats['errors']}"
        )
        
        # Log triggered alerts for debugging
        if stats['triggered'] > 0:
            logger.info(f"🎯 {stats['triggered']} alerts were triggered this cycle")
        
        # Log cooldown impact
        if stats['skipped_cooldown'] > 0:
            logger.info(f"⏸️  {stats['skipped_cooldown']} alerts skipped due to 4-hour cooldown")
        
        return stats
        
    except Exception as e:
        logger.error(f"💥 Alert check failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return {
            "checked": 0, 
            "triggered": 0, 
            "skipped_cooldown": 0,
            "condition_false": 0,
            "errors": 1
        }
        
    finally:
        db.close()
        logger.debug("✅ Database session closed")


def get_alert_check_status() -> Dict:
    """
    Get current status of alert checking system with cooldown info.
    Useful for monitoring and debugging.
    
    Returns:
        Dict: Alert system statistics
    """
    db = SessionLocal()
    try:
        from app.models import Alert, AlertTriggerLog
        
        # Count active alerts
        total_alerts = db.query(Alert).filter(Alert.enabled == True).count()
        
        # Count recently triggered alerts (last hour)
        one_hour_ago = datetime.utcnow() - timedelta(hours=1)
        recent_triggers = db.query(AlertTriggerLog).filter(
            AlertTriggerLog.triggered_at > one_hour_ago
        ).count()
        
        # Count alerts currently in cooldown
        four_hours_ago = datetime.utcnow() - timedelta(hours=4)
        alerts_in_cooldown = db.query(Alert).filter(
            Alert.enabled == True,
            Alert.last_triggered_at > four_hours_ago
        ).count()
        
        # Count alerts by type
        alert_types = {}
        type_counts = db.query(
            Alert.alert_type, 
            func.count(Alert.id)
        ).filter(
            Alert.enabled == True
        ).group_by(Alert.alert_type).all()
        
        for alert_type, count in type_counts:
            alert_types[alert_type] = count
        
        # Get cooldown statistics
        cooldown_stats = {
            "total_active_alerts": total_alerts,
            "recent_triggers_1h": recent_triggers,
            "alerts_in_cooldown": alerts_in_cooldown,
            "alerts_ready_to_trigger": total_alerts - alerts_in_cooldown,
            "alerts_by_type": alert_types,
            "cooldown_period_hours": ALERT_COOLDOWN_HOURS,
            "last_check": datetime.utcnow().isoformat(),
            "status": "operational"
        }
        
        return cooldown_stats
        
    except Exception as e:
        logger.error(f"💥 Error getting alert status: {e}")
        return {
            "status": "error",
            "error": str(e),
            "cooldown_period_hours": ALERT_COOLDOWN_HOURS
        }
    finally:
        db.close()


def get_alert_cooldown_details(alert_id: int) -> Dict:
    """
    Get detailed cooldown information for a specific alert.
    
    Args:
        alert_id: ID of the alert to check
        
    Returns:
        Dict: Cooldown status and timing information
    """
    db = SessionLocal()
    try:
        alert = db.query(models.Alert).filter(models.Alert.id == alert_id).first()
        
        if not alert:
            return {"error": "Alert not found"}
        
        cooldown_info = {
            "alert_id": alert.id,
            "alert_type": alert.alert_type,
            "stock_symbol": alert.stock.symbol if alert.stock else "Unknown",
            "last_triggered_at": alert.last_triggered_at,
            "cooldown_period_hours": ALERT_COOLDOWN_HOURS,
            "can_trigger_now": True,
            "cooldown_status": "ready"
        }
        
        if alert.last_triggered_at:
            time_since_trigger = datetime.utcnow() - alert.last_triggered_at
            cooldown_remaining = timedelta(hours=ALERT_COOLDOWN_HOURS) - time_since_trigger
            
            if cooldown_remaining.total_seconds() > 0:
                cooldown_info["can_trigger_now"] = False
                cooldown_info["cooldown_remaining_minutes"] = int(cooldown_remaining.total_seconds() / 60)
                cooldown_info["cooldown_remaining_hours"] = round(cooldown_remaining.total_seconds() / 3600, 2)
                cooldown_info["cooldown_status"] = f"active_{cooldown_info['cooldown_remaining_minutes']}min"
                cooldown_info["will_be_ready_at"] = (alert.last_triggered_at + timedelta(hours=ALERT_COOLDOWN_HOURS)).isoformat()
            else:
                cooldown_info["cooldown_remaining_minutes"] = 0
                cooldown_info["cooldown_status"] = "expired"
        
        return cooldown_info
        
    except Exception as e:
        logger.error(f"💥 Error getting cooldown details: {e}")
        return {"error": str(e)}
    finally:
        db.close()


def test_alert_system():
    """
    Test function to verify alert checking works with cooldown logic.
    Useful for development and debugging.
    """
    logger.info("🧪 TESTING ALERT SYSTEM (with cooldown)")
    
    try:
        stats = check_alerts_sync()
        
        logger.info("🎯 TEST RESULTS:")
        logger.info(f"   ✅ Alerts checked: {stats['checked']}")
        logger.info(f"   ✅ Alerts triggered: {stats['triggered']}")
        logger.info(f"   ⏸️  Alerts skipped (cooldown): {stats['skipped_cooldown']}")
        logger.info(f"   ❌ Condition false: {stats['condition_false']}")
        logger.info(f"   💥 Errors: {stats['errors']}")
        
        if stats['checked'] > 0:
            success_rate = ((stats['checked'] - stats['errors']) / stats['checked']) * 100
            cooldown_rate = (stats['skipped_cooldown'] / stats['checked']) * 100 if stats['checked'] > 0 else 0
            logger.info(f"📊 SUCCESS RATE: {success_rate:.1f}%")
            logger.info(f"📊 COOLDOWN RATE: {cooldown_rate:.1f}%")
        
        return stats
        
    except Exception as e:
        logger.error(f"💥 Test failed: {e}")
        return None


def get_alerts_near_cooldown(threshold_minutes: int = 30) -> List[Dict]:
    """
    Get alerts that are about to come out of cooldown.
    Useful for monitoring and predictive analytics.
    
    Args:
        threshold_minutes: Minutes before cooldown expires to consider "near"
        
    Returns:
        List of alerts nearing cooldown expiration
    """
    db = SessionLocal()
    try:
        time_threshold = datetime.utcnow() - timedelta(hours=ALERT_COOLDOWN_HOURS) + timedelta(minutes=threshold_minutes)
        
        alerts_near_cooldown = db.query(models.Alert).filter(
            models.Alert.enabled == True,
            models.Alert.last_triggered_at.isnot(None),
            models.Alert.last_triggered_at <= time_threshold
        ).all()
        
        result = []
        for alert in alerts_near_cooldown:
            time_until_ready = (alert.last_triggered_at + timedelta(hours=ALERT_COOLDOWN_HOURS)) - datetime.utcnow()
            minutes_until_ready = max(0, int(time_until_ready.total_seconds() / 60))
            
            result.append({
                "alert_id": alert.id,
                "stock_symbol": alert.stock.symbol if alert.stock else "Unknown",
                "alert_type": alert.alert_type,
                "last_triggered_at": alert.last_triggered_at.isoformat(),
                "minutes_until_ready": minutes_until_ready,
                "will_be_ready_at": (alert.last_triggered_at + timedelta(hours=ALERT_COOLDOWN_HOURS)).isoformat()
            })
        
        return sorted(result, key=lambda x: x["minutes_until_ready"])
        
    except Exception as e:
        logger.error(f"💥 Error getting alerts near cooldown: {e}")
        return []
    finally:
        db.close()


if __name__ == "__main__":
    # Manual test
    test_alert_system()
    
    # Show cooldown status
    status = get_alert_check_status()
    print("🔔 Alert System Status:")
    print(f"   Active Alerts: {status.get('total_active_alerts', 0)}")
    print(f"   In Cooldown: {status.get('alerts_in_cooldown', 0)}")
    print(f"   Ready to Trigger: {status.get('alerts_ready_to_trigger', 0)}")