# app/routers/telegram_router.py - COMPLETELY FIXED
"""
Handles Telegram account linking (for polling setup)
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import random
import string
import logging
from pydantic import BaseModel

from app import models, schemas, database
from app.config import settings
from app.services.notification_service import TelegramService

logger = logging.getLogger("telegram_router")
router = APIRouter(prefix="/telegram", tags=["Telegram"])


class TelegramAccountOut(BaseModel):
    """Response when returning Telegram account info"""
    id: int
    telegram_user_id: str
    chat_id: str
    username: str | None = None 
    first_name: str | None = None 
    is_verified: bool
    verified_at: datetime = None
    created_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# REST API ENDPOINTS FOR APP (POLLING SETUP)
# ============================================================================

@router.post("/verify-code")
def verify_telegram_code(
    user_id: int = Query(..., description="User ID"),
    code: str = Query(..., description="6-digit verification code"),
    db: Session = Depends(database.get_db)
) -> dict:
    """
    Backend endpoint called by BearBells app after user enters verification code.
    """
    try:
        # Create TelegramService instance INSIDE the function
        telegram_service = TelegramService() 
        
        # Get user
        user = db.query(models.User).filter(models.User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Find active verification record
        verification = db.query(models.TelegramVerification).filter(
            models.TelegramVerification.verification_code == code,
            models.TelegramVerification.is_used == False,
            models.TelegramVerification.expires_at > datetime.utcnow()
        ).first()
        
        if not verification:
            raise HTTPException(status_code=400, detail="Invalid or expired code")
        
        # Check if user already has Telegram account
        existing_account = db.query(models.TelegramAccount).filter(
            models.TelegramAccount.user_id == user_id
        ).first()
        
        if existing_account:
            # Update existing account with new chat_id
            existing_account.chat_id = verification.chat_id
            existing_account.is_verified = True
            existing_account.verified_at = datetime.utcnow()
            telegram_account = existing_account
            logger.info(f"✅ Updated existing Telegram account for user {user_id}")
        else:
            # Create new TelegramAccount
            telegram_account = models.TelegramAccount(
                user_id=user_id,
                chat_id=verification.chat_id,
                telegram_user_id=verification.chat_id,
                is_verified=True,
                verified_at=datetime.utcnow()
            )
            db.add(telegram_account)
            logger.info(f"✅ Created new Telegram account for user {user_id}")
        
        # Mark verification as used and link to user
        verification.is_used = True
        verification.used_at = datetime.utcnow()
        verification.user_id = user_id
        
        db.commit()
        db.refresh(telegram_account)
        
        # Send success message to Telegram
        success_msg = """
✅ *Your Telegram account is now linked to BearBells!*

You will receive real-time stock alerts here for:
• 🎯 Target prices reached
• 🛑 Stop-loss triggers  
• 📊 Portfolio updates
• ⚠️ Price movements

Happy investing! 📈
        """.strip()
        
        telegram_service.send_alert_message(verification.chat_id, success_msg)
        
        logger.info(f"✅ Telegram account linked for user {user_id}, chat_id {verification.chat_id}")
        
        return {
            "status": "success",
            "message": "Telegram account linked successfully",
            "telegram_account": TelegramAccountOut.from_orm(telegram_account)
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error verifying code: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/account", response_model=TelegramAccountOut)
def get_telegram_account(
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """Get user's linked Telegram account"""
    telegram_account = db.query(models.TelegramAccount).filter(
        models.TelegramAccount.user_id == user_id
    ).first()
    
    if not telegram_account:
        raise HTTPException(status_code=404, detail="No Telegram account linked")
    
    return telegram_account


@router.delete("/account")
def unlink_telegram_account(
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """Unlink Telegram account"""
    telegram_account = db.query(models.TelegramAccount).filter(
        models.TelegramAccount.user_id == user_id
    ).first()
    
    if not telegram_account:
        raise HTTPException(status_code=404, detail="No Telegram account linked")
    
    db.delete(telegram_account)
    db.commit()
    
    logger.info(f"✅ Telegram account unlinked for user {user_id}")
    return {"message": "Telegram account unlinked"}


@router.get("/status")
def get_telegram_status(
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """Get Telegram linking status for user"""
    telegram_account = db.query(models.TelegramAccount).filter(
        models.TelegramAccount.user_id == user_id
    ).first()
    
    pending_verification = db.query(models.TelegramVerification).filter(
        models.TelegramVerification.user_id == user_id,
        models.TelegramVerification.is_used == False,
        models.TelegramVerification.expires_at > datetime.utcnow()
    ).first()
    
    return {
        "has_linked_account": telegram_account is not None,
        "is_verified": telegram_account.is_verified if telegram_account else False,
        "has_pending_verification": pending_verification is not None,
        "chat_id": telegram_account.chat_id if telegram_account else None
    }


@router.post("/test-message")
def test_telegram_message(
    user_id: int = Query(..., description="User ID"),
    db: Session = Depends(database.get_db)
):
    """Send a test message to user's Telegram account"""
    try:
        # Create TelegramService instance INSIDE the function
        telegram_service = TelegramService()
        
        telegram_account = db.query(models.TelegramAccount).filter(
            models.TelegramAccount.user_id == user_id,
            models.TelegramAccount.is_verified == True
        ).first()
        
        if not telegram_account:
            raise HTTPException(status_code=404, detail="No verified Telegram account linked")
        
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
        logger.error(f"❌ Error sending test Telegram: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")