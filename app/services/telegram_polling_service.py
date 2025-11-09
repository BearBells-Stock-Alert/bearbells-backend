# app/services/telegram_polling_service.py
import os
import logging
import threading
import time
import requests
from app import models
from app.database import SessionLocal
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import random
import string

logger = logging.getLogger("telegram_polling")

class TelegramPollingService:
    """
    Polls Telegram for messages with Render conflict handling
    """
    
    def __init__(self, bot_token: str):
        self.bot_token = bot_token
        self.api_url = f"https://api.telegram.org/bot{bot_token}"
        self.offset = 0  # Last update ID
        self.running = False
        self.thread = None
        self.conflict_count = 0
        self.max_conflicts = 3
        self.instance_id = random.randint(1000, 9999)  # Unique ID for this instance
    
    def start(self):
        """Start polling in background thread with conflict check"""
        if self.running:
            logger.warning(f"Instance {self.instance_id}: Polling already running")
            return
        
        # Check environment and conflict status
        environment = os.getenv("ENVIRONMENT", "development")
        
        # In production, do a conflict check first
        if environment == "production":
            if not self._can_safely_start():
                logger.warning(f"Instance {self.instance_id}: Conflict detected, not starting polling")
                return
        
        self.running = True
        self.thread = threading.Thread(target=self._poll_loop, daemon=True)
        self.thread.start()
        logger.info(f"Instance {self.instance_id}: ✅ Telegram polling started")
    
    def _can_safely_start(self):
        """Check if we can safely start polling without conflicts"""
        try:
            # Try a quick test request to detect conflicts
            test_url = f"{self.api_url}/getMe"
            response = requests.get(test_url, timeout=5)
            
            if response.status_code == 409:
                logger.warning(f"Instance {self.instance_id}: Conflict detected during startup")
                return False
                
            return True
        except Exception as e:
            logger.warning(f"Instance {self.instance_id}: Startup check failed: {e}")
            return True  # Proceed anyway if check fails
    
    def stop(self):
        """Stop polling"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        logger.info(f"Instance {self.instance_id}: ✅ Telegram polling stopped")
    
    def _poll_loop(self):
        """Main polling loop with conflict handling"""
        while self.running:
            try:
                self._get_updates()
                time.sleep(1)  # Increased from 0.5 to reduce load
            except Exception as e:
                logger.error(f"Instance {self.instance_id}: Polling error: {e}")
                time.sleep(5)  # Wait longer before retry
    
    def _get_updates(self):
        """Get updates from Telegram with conflict handling"""
        try:
            url = f"{self.api_url}/getUpdates"
            params = {
                "offset": self.offset,
                "timeout": 20,  # Reduced from 30
                "allowed_updates": ["message"]
            }
            
            response = requests.get(url, params=params, timeout=25)
            
            if response.status_code == 409:
                # Conflict detected - another instance is running
                self.conflict_count += 1
                logger.warning(f"Instance {self.instance_id}: Telegram conflict #{self.conflict_count}")
                
                if self.conflict_count >= self.max_conflicts:
                    logger.error(f"Instance {self.instance_id}: Too many conflicts, stopping polling")
                    self.running = False
                    return
                
                # Wait longer before retry on conflict
                time.sleep(10)
                return
            
            if response.status_code != 200:
                logger.error(f"Instance {self.instance_id}: Telegram error: {response.text}")
                time.sleep(5)
                return
            
            # Reset conflict count on successful request
            if self.conflict_count > 0:
                logger.info(f"Instance {self.instance_id}: Conflict resolved, resetting counter")
                self.conflict_count = 0
            
            updates = response.json().get("result", [])
            
            for update in updates:
                self._handle_update(update)
                self.offset = update["update_id"] + 1
        
        except requests.exceptions.RequestException as e:
            logger.error(f"Instance {self.instance_id}: Network error getting updates: {e}")
            time.sleep(5)
        except Exception as e:
            logger.error(f"Instance {self.instance_id}: Error getting updates: {e}")
            time.sleep(5)
    
    def _handle_update(self, update: dict):
        """Process update from Telegram"""
        try:
            if "message" not in update:
                return
            
            message = update["message"]
            text = message.get("text", "").strip()
            chat_id = str(message.get("chat", {}).get("id"))
            telegram_user_id = str(message.get("from", {}).get("id"))
            first_name = message.get("from", {}).get("first_name")
            username = message.get("from", {}).get("username")
            
            logger.info(f"Instance {self.instance_id}: 📨 Received: {text[:50]} from {telegram_user_id}")
            
            # Handle /start command
            if text.startswith("/start"):
                self._handle_start_command(chat_id, telegram_user_id, first_name, username)
            
            # Handle verification code (6 digits)
            elif text.isdigit() and len(text) == 6:
                self._handle_verification_code(chat_id, telegram_user_id, text)
            
            # Handle /help
            elif text == "/help":
                self._handle_help(chat_id)
        
        except Exception as e:
            logger.error(f"Instance {self.instance_id}: Error handling update: {e}")
    
    def _handle_start_command(self, chat_id, telegram_user_id, first_name, username):
        """Handle /start command"""
        db = SessionLocal()
        try:
            # Generate verification code
            code = ''.join(random.choices(string.digits, k=6))
            expires_at = datetime.utcnow() + timedelta(minutes=10)
            
            # Check if verification already exists
            existing = db.query(models.TelegramVerification).filter(
                models.TelegramVerification.chat_id == chat_id,
                models.TelegramVerification.is_used == False,
                models.TelegramVerification.expires_at > datetime.utcnow()
            ).first()
            
            if existing:
                code = existing.verification_code
                logger.info(f"Instance {self.instance_id}: Reusing code for {chat_id}")
            else:
                # Create new verification
                verification = models.TelegramVerification(
                    verification_code=code,
                    chat_id=chat_id,
                    expires_at=expires_at
                )
                db.add(verification)
                db.commit()
            
            # Send message
            message = f"""
👋 *Welcome to BearBells!*

Your verification code is:

`{code}`

📱 Go to the BearBells app and enter this code to link your Telegram account.

⏱️ This code expires in 10 minutes.
            """.strip()
            
            self.send_message(chat_id, message)
            logger.info(f"Instance {self.instance_id}: ✅ Code sent to {chat_id}")
        
        except Exception as e:
            logger.error(f"Instance {self.instance_id}: Error in /start: {e}")
            db.rollback()
        finally:
            db.close()
    
    def _handle_verification_code(self, chat_id, telegram_user_id, code):
        """Handle verification code entry"""
        db = SessionLocal()
        try:
            verification = db.query(models.TelegramVerification).filter(
                models.TelegramVerification.verification_code == code,
                models.TelegramVerification.chat_id == chat_id,
                models.TelegramVerification.is_used == False,
                models.TelegramVerification.expires_at > datetime.utcnow()
            ).first()
            
            if not verification:
                self.send_message(chat_id, "❌ Invalid or expired code. Please try /start again.")
                return
            
            # Mark as used
            verification.is_used = True
            verification.used_at = datetime.utcnow()
            db.commit()
            
            self.send_message(chat_id, "✅ Code verified! Now complete the linking in the BearBells app.")
            logger.info(f"Instance {self.instance_id}: ✅ Code {code} verified")
        
        except Exception as e:
            logger.error(f"Instance {self.instance_id}: Error verifying code: {e}")
            db.rollback()
        finally:
            db.close()
    
    def _handle_help(self, chat_id):
        """Handle /help command"""
        message = """
*🆘 BearBells Help*

Your Telegram account is linked to BearBells. You will receive alerts here when:

- 🎯 Stock reaches target price
- 🛑 Stock hits stop loss
- 📉 Price falls below buying cost
- ⚠️ Important portfolio changes

To manage alerts: Visit the BearBells app settings.
        """.strip()
        
        self.send_message(chat_id, message)
    
    def send_message(self, chat_id: str, text: str) -> bool:
        """Send message to user"""
        try:
            url = f"{self.api_url}/sendMessage"
            payload = {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "Markdown"
            }
            
            response = requests.post(url, json=payload, timeout=10)
            
            if response.status_code == 200:
                logger.info(f"Instance {self.instance_id}: ✅ Message sent to {chat_id}")
                return True
            else:
                logger.error(f"Instance {self.instance_id}: Send failed: {response.text}")
                return False
        
        except Exception as e:
            logger.error(f"Instance {self.instance_id}: Error sending message: {e}")
            return False