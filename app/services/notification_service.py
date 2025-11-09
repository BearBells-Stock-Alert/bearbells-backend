# app/services/notification_service.py
"""
Notification service that handles sending alerts via Telegram and Gmail.
"""

import logging
import os
import smtplib
from typing import Optional, List, Tuple
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import resend
from sqlalchemy.orm import Session

import requests
from app import models, schemas
from app.config import settings

logger = logging.getLogger("notification_service")

# COOLDOWN PERIOD - 4 hours
ALERT_COOLDOWN_HOURS = 4
ALERT_COOLDOWN = timedelta(hours=ALERT_COOLDOWN_HOURS)

# ============================================================================
# GMAIL SERVICE
# ============================================================================

# class GmailService:
#     """Send email notifications via Gmail SMTP"""
    
#     def __init__(self):
#         self.smtp_server = "smtp.gmail.com"
#         self.smtp_port = 587
#         self.sender_email = settings.gmail_sender_email
#         self.sender_password = settings.gmail_sender_password
    
#     def send_alert_email(self, recipient_email: str, subject: str, body: str) -> bool:
#         """
#         Send an alert email to user
        
#         Args:
#             recipient_email: Email to send to
#             subject: Email subject
#             body: Email body (HTML)
        
#         Returns:
#             True if successful, False otherwise
#         """
#         try:
#             # TEMPORARY FIX: Simulate email success in Render environment
#             # Comment out actual SMTP code for now since it's blocked in Render
#             logger.info(f"📧 [EMAIL SIMULATED] To: {recipient_email}, Subject: {subject}")
#             logger.info(f"📧 Email body preview: {body[:200]}...")
#             return True  # Simulate success for now
            
#             # Actual SMTP code (commented out for Render):
#             # Create message
#             # message = MIMEMultipart("alternative")
#             # message["Subject"] = subject
#             # message["From"] = self.sender_email
#             # message["To"] = recipient_email
            
#             # # Attach HTML body
#             # html_part = MIMEText(body, "html")
#             # message.attach(html_part)
            
#             # # Send via SMTP
#             # with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
#             #     server.starttls()
#             #     server.login(self.sender_email, self.sender_password)
#             #     server.sendmail(self.sender_email, recipient_email, message.as_string())
            
#             # logger.info(f"✅ Email sent to {recipient_email}")
#             # return True
        
#         except Exception as e:
#             logger.error(f"❌ Failed to send email to {recipient_email}: {e}")
#             return False
    
#     def generate_alert_html(self, alert_data: dict) -> str:
#         """Generate HTML email body for alert"""
#         return f"""
#         <html>
#             <body style="font-family: Arial, sans-serif;">
#                 <h2 style="color: #2c3e50;">🔔 Stock Alert Triggered</h2>
                
#                 <div style="background-color: #ecf0f1; padding: 15px; border-radius: 5px;">
#                     <p><strong>Stock:</strong> {alert_data['stock_symbol']} ({alert_data['stock_name']})</p>
#                     <p><strong>Current Price:</strong> ₹{alert_data['current_price']}</p>
#                     <p><strong>Alert Type:</strong> {alert_data['alert_type']}</p>
#                     <p><strong>Threshold:</strong> ₹{alert_data['threshold']}</p>
#                     <p><strong>Time:</strong> {alert_data['triggered_at']}</p>
#                 </div>
                
#                 <p style="margin-top: 20px;">
#                     <a href="https://bearbells.com/portfolio" style="background-color: #3498db; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">
#                         View Portfolio
#                     </a>
#                 </p>
                
#                 <hr style="margin-top: 30px; color: #ecf0f1;">
#                 <p style="color: #7f8c8d; font-size: 12px;">
#                     This is an automated alert from BearBells. 
#                     <a href="https://bearbells.com/settings/alerts" style="color: #3498db;">Manage your alerts</a>
#                 </p>
#             </body>
#         </html>
#         """


# Install: pip install resend


# In your notification_service.py - replace GmailService with:


class ResendEmailService:
    """Send email notifications via Resend API"""
    
    def __init__(self):
        self.api_key = settings.resend_api_key
        self.sender_email = settings.resend_sender_email
        # Initialize Resend
        resend.api_key = self.api_key
    
    def send_alert_email(self, recipient_email: str, subject: str, body: str) -> bool:
        """
        Send an alert email using Resend
        """
        try:
            params = {
                "from": self.sender_email,
                "to": [recipient_email],
                "subject": subject,
                "html": body,
            }
            
            response = resend.Emails.send(params)
            logger.info(f"✅ Resend email sent to {recipient_email}, ID: {response['id']}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Resend email failed to {recipient_email}: {e}")
            return False
    
    def generate_alert_html(self, alert_data: dict) -> str:
        """Generate HTML email body for alert"""
        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; margin: 0; padding: 0; }}
                .container {{ max-width: 600px; margin: 0 auto; background: #ffffff; }}
                .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px 20px; text-align: center; }}
                .content {{ padding: 30px; background: #f9f9f9; }}
                .alert-box {{ background: white; padding: 20px; border-radius: 10px; border-left: 5px solid #667eea; margin: 20px 0; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
                .footer {{ text-align: center; padding: 20px; font-size: 12px; color: #666; background: #f1f1f1; }}
                .button {{ background: #667eea; color: white; padding: 12px 25px; text-decoration: none; border-radius: 5px; display: inline-block; font-weight: bold; }}
                .stock-info {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin: 15px 0; }}
                .info-item {{ padding: 8px; background: #f8f9fa; border-radius: 5px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>🔔 Stock Alert Triggered</h1>
                    <p>BearBells - Your Personal Stock Assistant</p>
                </div>
                <div class="content">
                    <div class="alert-box">
                        <h2 style="margin-top: 0; color: #2c3e50;">{alert_data['stock_symbol']} - {alert_data['stock_name']}</h2>
                        
                        <div class="stock-info">
                            <div class="info-item">
                                <strong>Current Price</strong><br>
                                <span style="font-size: 18px; color: #27ae60; font-weight: bold;">₹{alert_data['current_price']}</span>
                            </div>
                            <div class="info-item">
                                <strong>Alert Type</strong><br>
                                {alert_data['alert_type']}
                            </div>
                            <div class="info-item">
                                <strong>Threshold</strong><br>
                                ₹{alert_data['threshold']}
                            </div>
                            <div class="info-item">
                                <strong>Time</strong><br>
                                {alert_data['triggered_at']}
                            </div>
                        </div>
                    </div>
                    
                    <p style="text-align: center; margin: 30px 0;">
                        <a href="https://bearbells-frontend.vercel.app/portfolio" class="button">View Your Portfolio</a>
                    </p>
                </div>
                <div class="footer">
                    <p>This is an automated alert from <strong>BearBells Stock Alert System</strong></p>
                    <p>
                        <a href="https://bearbells-frontend.vercel.app/settings" style="color: #667eea; text-decoration: none;">Manage Alerts</a> • 
                        <a href="https://bearbells-frontend.vercel.app" style="color: #667eea; text-decoration: none;">Visit Dashboard</a>
                    </p>
                    <p style="margin-top: 15px; font-size: 11px; color: #999;">
                        If you wish to stop receiving these alerts, please update your notification preferences.
                    </p>
                </div>
            </div>
        </body>
        </html>
        """


# ============================================================================
# TELEGRAM SERVICE
# ============================================================================

class TelegramService:
    """Send notifications via Telegram Bot API"""
    
    def __init__(self):
        self.bot_token = settings.telegram_bot_token
        self.api_url = f"https://api.telegram.org/bot{self.bot_token}"
    
    def send_alert_message(self, chat_id: str, text: str) -> bool:
        """
        Send alert message to Telegram chat
        
        Args:
            chat_id: Telegram chat ID
            text: Message text (supports Markdown)
        
        Returns:
            True if successful, False otherwise
        """
        try:
            url = f"{self.api_url}/sendMessage"
            payload = {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "Markdown"
            }
            
            response = requests.post(url, json=payload, timeout=10)
            
            if response.status_code == 200:
                logger.info(f"✅ Telegram message sent to chat {chat_id}")
                return True
            else:
                logger.error(f"❌ Telegram API error: {response.text}")
                return False
        
        except Exception as e:
            logger.error(f"❌ Failed to send Telegram message: {e}")
            return False
    
    def generate_alert_message(self, alert_data: dict) -> str:
        """Generate Markdown message for Telegram"""
        return f"""
*🔔 Stock Alert Triggered!*

*Stock:* {alert_data['stock_symbol']}
*{alert_data['stock_name']}*

*Current Price:* ₹{alert_data['current_price']}
*Alert Type:* {alert_data['alert_type']}
*Threshold:* ₹{alert_data['threshold']}
*Time:* {alert_data['triggered_at']}

💡 Check your portfolio for more details!
        """.strip()
    
    def generate_verification_code_message(self, code: str) -> str:
        """Generate verification code message"""
        return f"""
*🔐 BearBells Verification Code*

Your verification code is:

`{code}`

Enter this code in the BearBells app to link your Telegram account.

⏱️ This code expires in 10 minutes.
        """.strip()


# ============================================================================
# ALERT DISPATCHER
# ============================================================================

class AlertDispatcher:
    """Main service to dispatch alerts with cooldown logic"""
    
    def __init__(self, db: Session):
        self.db = db
        # self.gmail = GmailService()
        self.gmail = ResendEmailService()
        self.telegram = TelegramService()
    
    def trigger_alert(self, alert: models.Alert, stock: models.Stock, current_price: float) -> bool:
        """
        Trigger an alert by sending notifications via configured channels
        
        Args:
            alert: Alert model instance
            stock: Stock model instance
            current_price: Current stock price
        
        Returns:
            True if at least one notification channel succeeded
        """
        try:
            # Check cooldown first
            should_trigger, reason = should_trigger_alert_with_cooldown(alert, current_price)
            if not should_trigger:
                logger.debug(f"⏳ Alert {alert.id} skipped: {reason}")
                return False
            
            user = alert.user
            alert_data = {
                'stock_symbol': stock.symbol,
                'stock_name': stock.name,
                'current_price': current_price,
                'alert_type': alert.alert_type if hasattr(alert, 'alert_type') else alert.comparison,
                'threshold': alert.threshold,
                'triggered_at': datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            success_channels = []
            errors = []
            
            # 📧 Try email
            if user.email:
                try:
                    subject = f"🔔 Stock Alert: {stock.symbol} reached ₹{current_price}"
                    body = self.gmail.generate_alert_html(alert_data)
                    if self.gmail.send_alert_email(user.email, subject, body):
                        success_channels.append("email")
                        self._log_notification(user.id, "email", alert.id, True)
                        logger.info(f"📧 Email notification sent for alert {alert.id}")
                    else:
                        errors.append("email_failed")
                        self._log_notification(user.id, "email", alert.id, False)
                        logger.warning(f"📧 Email failed for alert {alert.id}")
                except Exception as e:
                    errors.append(f"email_error: {str(e)}")
                    self._log_notification(user.id, "email", alert.id, False)
                    logger.error(f"📧 Email exception for alert {alert.id}: {e}")
            
            # 💬 Try telegram
            telegram_account = self.db.query(models.TelegramAccount).filter(
                models.TelegramAccount.user_id == user.id,
                models.TelegramAccount.is_verified == True
            ).first()
            
            if telegram_account and telegram_account.chat_id:
                try:
                    message = self.telegram.generate_alert_message(alert_data)
                    if self.telegram.send_alert_message(telegram_account.chat_id, message):
                        success_channels.append("telegram")
                        self._log_notification(user.id, "telegram", alert.id, True)
                        logger.info(f"💬 Telegram notification sent for alert {alert.id}")
                    else:
                        errors.append("telegram_failed")
                        self._log_notification(user.id, "telegram", alert.id, False)
                        logger.warning(f"💬 Telegram failed for alert {alert.id}")
                except Exception as e:
                    errors.append(f"telegram_error: {str(e)}")
                    self._log_notification(user.id, "telegram", alert.id, False)
                    logger.error(f"💬 Telegram exception for alert {alert.id}: {e}")
            else:
                errors.append("no_telegram_account")
                logger.debug(f"💬 No verified Telegram account for user {user.id}")
            
            # ✅ FIXED: Update cooldown REGARDLESS of notification success
            # This prevents the same alert from retrying constantly
            alert.last_triggered_at = datetime.utcnow()
            self.db.commit()
            self._log_alert_trigger(alert, current_price, reason)
            
            # Log detailed results
            if success_channels:
                logger.info(f"✅ Alert {alert.id} successfully sent via {success_channels}")
                return True
            else:
                logger.warning(f"⚠️ Alert {alert.id} condition met but all notifications failed. Errors: {errors}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Critical error triggering alert {alert.id}: {e}")
            return False
    
    def _log_notification(self, user_id: int, channel: str, alert_id: int, success: bool):
        """Log notification attempt"""
        try:
            notification_log = models.NotificationLog(
                user_id=user_id,
                channel=channel,
                alert_id=alert_id,
                success=success,
                sent_at=datetime.utcnow()
            )
            self.db.add(notification_log)
            self.db.commit()
        except Exception as e:
            logger.error(f"Failed to log notification: {e}")
    
    def _log_alert_trigger(self, alert: models.Alert, current_price: float, reason: str):
        """Log alert trigger for audit trail"""
        try:
            trigger_log = models.AlertTriggerLog(
                alert_id=alert.id,
                price_at_trigger=current_price,
                triggered_at=datetime.utcnow()
            )
            self.db.add(trigger_log)
            self.db.commit()
            
            logger.info(
                f"📝 Alert {alert.id} trigger logged - "
                f"Price: ₹{current_price}, Reason: {reason}"
            )
        except Exception as e:
            logger.error(f"Failed to log alert trigger: {e}")


# ============================================================================
# ALERT CHECKER - Runs periodically to check if alerts should trigger
# ============================================================================

def check_and_trigger_alerts(db: Session) -> dict:
    """
    Check all active alerts against current stock prices.
    Should be called periodically (e.g., every minute during market hours)
    
    Args:
        db: Database session
    
    Returns:
        Dictionary with stats on triggered alerts
    """
    stats = {"checked": 0, "triggered": 0, "errors": 0}
    
    try:
        # Get all enabled alerts
        alerts = db.query(models.Alert).filter(
            models.Alert.enabled == True
        ).all()
        
        dispatcher = AlertDispatcher(db)
        
        for alert in alerts:
            stats["checked"] += 1
            
            try:
                stock = alert.stock
                if not stock or not stock.last_price:
                    continue
                
                # Check if alert threshold is met
                if should_trigger_alert(alert, stock.last_price):
                    if dispatcher.trigger_alert(alert, stock, stock.last_price):
                        stats["triggered"] += 1
            
            except Exception as e:
                logger.error(f"Error checking alert {alert.id}: {e}")
                stats["errors"] += 1
        
        logger.info(f"📊 Alert check complete: {stats}")
        return stats
    
    except Exception as e:
        logger.error(f"❌ Critical error in check_and_trigger_alerts: {e}")
        return stats


def should_trigger_alert(alert: models.Alert, current_price: float) -> bool:
    """
    Determine if alert should trigger based on comparison operator and threshold
    
    Args:
        alert: Alert model instance
        current_price: Current stock price
    
    Returns:
        True if alert should trigger
    """
    comparison = alert.comparison
    threshold = alert.threshold
    
    if comparison == "gte":  # Greater than or equal
        return current_price >= threshold
    elif comparison == "lte":  # Less than or equal
        return current_price <= threshold
    elif comparison == "eq":  # Equal
        return abs(current_price - threshold) < 0.01  # Float comparison
    elif comparison == "gt":  # Greater than
        return current_price > threshold
    elif comparison == "lt":  # Less than
        return current_price < threshold
    
    return False


def should_trigger_alert_with_cooldown(alert: models.Alert, current_price: float) -> Tuple[bool, str]:
    """
    Enhanced alert checking with 4-hour cooldown logic.
    
    Returns:
        Tuple of (should_trigger: bool, reason: str)
    """
    # First check if basic condition is met
    basic_condition_met = should_trigger_alert(alert, current_price)
    
    if not basic_condition_met:
        # Condition is false - reset cooldown tracking
        if alert.last_triggered_at is not None:
            logger.debug(f"Alert {alert.id} condition false - cooldown reset")
        return False, "condition_not_met"
    
    # Condition is true - check cooldown
    if alert.last_triggered_at is None:
        # Never triggered before - OK to trigger
        return True, "first_trigger"
    
    # Calculate time since last trigger
    time_since_last_trigger = datetime.utcnow() - alert.last_triggered_at
    
    if time_since_last_trigger >= ALERT_COOLDOWN:
        # Cooldown period has passed - OK to trigger again
        return True, "cooldown_expired"
    else:
        # Still in cooldown period - don't trigger
        remaining_time = ALERT_COOLDOWN - time_since_last_trigger
        remaining_minutes = int(remaining_time.total_seconds() / 60)
        logger.debug(
            f"Alert {alert.id} in cooldown - {remaining_minutes} minutes remaining"
        )
        return False, f"in_cooldown_{remaining_minutes}_min"


def check_and_trigger_alerts_with_cooldown(db: Session) -> dict:
    """
    Enhanced alert checker with 4-hour cooldown logic.
    
    Returns:
        Dictionary with detailed stats
    """
    stats = {
        "checked": 0, 
        "triggered": 0, 
        "skipped_cooldown": 0,
        "condition_false": 0,
        "errors": 0
    }
    
    try:
        # Get all enabled alerts
        alerts = db.query(models.Alert).filter(
            models.Alert.enabled == True
        ).all()
        
        dispatcher = AlertDispatcher(db)
        
        for alert in alerts:
            stats["checked"] += 1
            
            try:
                stock = alert.stock
                if not stock or not stock.last_price:
                    stats["condition_false"] += 1
                    continue
                
                # Use enhanced cooldown checking
                should_trigger, reason = should_trigger_alert_with_cooldown(
                    alert, stock.last_price
                )
                
                if should_trigger:
                    notification_sent = dispatcher.trigger_alert(alert, stock, stock.last_price)
                    if notification_sent:
                        stats["triggered"] += 1
                    else:
                        # Alert condition was met but notifications failed
                        stats["errors"] += 1
                        logger.warning(f"⚠️ Alert {alert.id} condition met but notifications failed")
                else:
                    if "cooldown" in reason:
                        stats["skipped_cooldown"] += 1
                    else:
                        stats["condition_false"] += 1
            
            except Exception as e:
                logger.error(f"Error checking alert {alert.id}: {e}")
                stats["errors"] += 1
        
        logger.info(
            f"📊 Alert check with cooldown: "
            f"Checked: {stats['checked']}, "
            f"Triggered: {stats['triggered']}, "
            f"Skipped (cooldown): {stats['skipped_cooldown']}, "
            f"Condition false: {stats['condition_false']}, "
            f"Errors: {stats['errors']}"
        )
        return stats
    
    except Exception as e:
        logger.error(f"❌ Critical error in check_and_trigger_alerts: {e}")
        return stats