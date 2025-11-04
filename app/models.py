"""
SQLAlchemy models (DB tables) for BearBells backend.

Each model corresponds to a table.
These work together with Pydantic schemas (schemas.py).
"""

# SQLAlchemy core + ORM
from datetime import datetime, timezone

import json
from sqlalchemy import JSON, Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

# Import Base (declarative base) from database.py
from app.database import Base


# -----------------------------
# User model
# -----------------------------
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    google_id = Column(String(255), unique=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    name = Column(String(255))
    created_at = Column(DateTime, default=func.now())  # Fixed

    # Relationships
    portfolio_items = relationship("PortfolioItem", back_populates="user")
    alerts = relationship("Alert", back_populates="user")
    watchlist_items = relationship("WatchlistItem", back_populates="user",  cascade="all, delete-orphan")


# -----------------------------
# Stock model
# -----------------------------
class Stock(Base):
    __tablename__ = "stocks"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(50), unique=True, index=True, nullable=False)
    name = Column(String(255))
    exchange = Column(String(50))

    last_price = Column(Float, nullable=True)
    last_price_at = Column(DateTime, nullable=True)

    fifty_two_week_high = Column(Float, nullable=True)
    fifty_two_week_low = Column(Float, nullable=True)
    market_cap = Column(Float, nullable=True)
    pe_ratio = Column(Float, nullable=True)
    dividend_yield = Column(Float, nullable=True)
    sector = Column(String(100), nullable=True)

    created_at = Column(DateTime, default=func.now())  # Fixed

    # Relationships
    portfolio_items = relationship("PortfolioItem", back_populates="stock")
    alerts = relationship("Alert", back_populates="stock")


# -----------------------------
# PortfolioItem model
# -----------------------------
class PortfolioItem(Base):
    __tablename__ = "portfolio_items"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    stock_id = Column(Integer, ForeignKey("stocks.id"))

    # 🎯 KEY CHANGE: Each entry represents ONE purchase
    buying_price = Column(Float, nullable=False)  # Price per share when bought
    quantity = Column(Float, nullable=False, default=1.0)  # Number of shares
    note = Column(String(255), nullable=True)  # e.g., "Bought during dip"
    
    # 🏷️ Metadata
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=func.now())  # Fixed
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())  # Fixed

    # 💰 Auto-calculated fields (updated by price updater)
    current_value = Column(Float, nullable=True)  # quantity × current_price
    profit_loss = Column(Float, nullable=True)    # current_value - total_invested

    # Relationships
    user = relationship("User", back_populates="portfolio_items")
    stock = relationship("Stock", back_populates="portfolio_items")
    alerts = relationship("Alert", back_populates="portfolio_item")


# -----------------------------
# Alert model
# -----------------------------
class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    stock_id = Column(Integer, ForeignKey("stocks.id"), nullable=True)
    portfolio_item_id = Column(Integer, ForeignKey("portfolio_items.id"), nullable=True)

    alert_type = Column(String(50), nullable=False)   # e.g., target, stop_loss, 52w_low
    threshold = Column(Float, nullable=False)
    comparison = Column(String(10), default="gte")    # gte, lte, eq
    enabled = Column(Boolean, default=True)

    last_triggered_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=func.now())  # Fixed

    # Relationships
    user = relationship("User", back_populates="alerts")
    stock = relationship("Stock", back_populates="alerts")
    portfolio_item = relationship("PortfolioItem", back_populates="alerts")


class AlertTriggerLog(Base):
    __tablename__ = "alert_trigger_logs"

    id = Column(Integer, primary_key=True, index=True)
    alert_id = Column(Integer, ForeignKey("alerts.id"))
    triggered_at = Column(DateTime, default=func.now())  # Fixed
    price_at_trigger = Column(Float, nullable=False)

    alert = relationship("Alert", backref="trigger_logs")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    message = Column(String(255), nullable=False)
    sent_at = Column(DateTime, default=func.now())  # Fixed
    channel = Column(String(50), default="email")  # email, sms, push
    status = Column(String(20), default="sent")

    user = relationship("User", backref="notifications")


# FIXED: TelegramAccount is now properly defined at module level
class TelegramAccount(Base):
    """
    Stores Telegram account info linked to a user.
    One user can have one Telegram account.
    """
    __tablename__ = "telegram_accounts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, index=True)
    
    # Telegram user info
    telegram_user_id = Column(String(255), unique=True, index=True)
    chat_id = Column(String(255), nullable=False, index=True)  # Where to send messages
    username = Column(String(255), nullable=True)  # @username if available
    first_name = Column(String(255), nullable=True)
    
    # Verification
    is_verified = Column(Boolean, default=False)
    verified_at = Column(DateTime, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now())  # Fixed
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())  # Fixed
    
    # Relationships
    user = relationship("User", backref="telegram_account")


# ============================================================================
# TELEGRAM VERIFICATION MODEL
# ============================================================================

class TelegramVerification(Base):
    """
    Stores temporary verification codes for linking Telegram accounts.
    """
    __tablename__ = "telegram_verifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    
    # Verification flow
    verification_code = Column(String(6), nullable=False, unique=True)
    chat_id = Column(String(255), nullable=False)  # Telegram chat_id from /start
    
    # Status
    is_used = Column(Boolean, default=False)
    used_at = Column(DateTime, nullable=True)
    
    # Expiration
    expires_at = Column(DateTime, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now())  # Fixed
    
    # Relationships
    user = relationship("User", backref="telegram_verifications")


# ============================================================================
# NOTIFICATION LOG MODEL (for audit trail)
# ============================================================================

class NotificationLog(Base):
    """
    Logs all notification sending attempts (success and failure).
    Useful for debugging and audit trail.
    """
    __tablename__ = "notification_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    alert_id = Column(Integer, ForeignKey("alerts.id"), nullable=True, index=True)
    
    # Notification details
    channel = Column(String(50), nullable=False)  # email, telegram, sms, push
    recipient = Column(String(255), nullable=True)  # email or chat_id
    
    # Status
    success = Column(Boolean, default=False)
    error_message = Column(Text, nullable=True)
    
    # Message content (for reference)
    subject = Column(String(255), nullable=True)  # For email
    message_preview = Column(Text, nullable=True)  # First 500 chars
    
    # Timestamps
    sent_at = Column(DateTime, default=func.now())  # Fixed
    
    # Relationships
    user = relationship("User", backref="notification_logs")
    alert = relationship("Alert", backref="notification_logs")


# ============================================================================
# NOTIFICATION PREFERENCE MODEL
# ============================================================================

class NotificationPreference(Base):
    """
    User preferences for notifications.
    """
    __tablename__ = "notification_preferences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, index=True)
    
    # Channel preferences
    email_enabled = Column(Boolean, default=True)
    telegram_enabled = Column(Boolean, default=False)
    sms_enabled = Column(Boolean, default=False)
    push_enabled = Column(Boolean, default=False)
    
    # Alert settings
    percent_threshold = Column(Float, default=2.0) 
    
    # Alert filtering
    only_important_alerts = Column(Boolean, default=False)  # Only target + stop loss
    quiet_hours_start = Column(Integer, nullable=True)  # 0-23 (hour in IST)
    quiet_hours_end = Column(Integer, nullable=True)    # 0-23
    
    # Notification grouping
    batch_notifications = Column(Boolean, default=False)  # Group alerts per hour?
    
    # Timestamps
    created_at = Column(DateTime, default=func.now())  # Fixed
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())  # Fixed
    
    # Relationships
    user = relationship("User", backref="notification_preference")

# class StockReport(Base):
#     __tablename__ = "stock_reports"
    
#     id = Column(Integer, primary_key=True, index=True)
#     user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
#     stock_id = Column(Integer, ForeignKey("stocks.id"), nullable=False)
#     report_type = Column(String(20))  # 'weekly', 'monthly', 'event', 'valuation'
#     analysis_data = Column(json)  # Complete analysis in JSON format
#     generated_at = Column(DateTime, default=datetime.utcnow)
#     pdf_path = Column(String(500), nullable=True)
    
#     # Relationships
#     user = relationship("User", back_populates="reports")
#     stock = relationship("Stock")

# class PriceEvent(Base):
    # __tablename__ = "price_events"
    
    # id = Column(Integer, primary_key=True, index=True)
    # stock_id = Column(Integer, ForeignKey("stocks.id"), nullable=False)
    # event_type = Column(String(50))  # 'price_drop', 'price_spike', 'volume_surge'
    # magnitude = Column(Float)  # Percentage change
    # timeframe = Column(String(20))  # '1h', '1d', '1w'
    # reason_analysis = Column(JSON)  # AI analysis of reasons
    # detected_at = Column(DateTime, default=datetime.utcnow)
    
    # # Relationships
    # stock = relationship("Stock")

class WatchlistItem(Base):
    __tablename__ = "watchlist"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    stock_id = Column(Integer, ForeignKey("stocks.id"), nullable=False)
    
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationships (optional but helpful)
    user = relationship("User", back_populates="watchlist_items")
    stock = relationship("Stock")

class StockReport(Base):
    __tablename__ = "stock_reports"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    stock_id = Column(Integer, ForeignKey("stocks.id"), nullable=False)
    report_text = Column(Text)  # final AI report
    data_json = Column(Text)    # raw metrics JSON stored as text
    created_at = Column(DateTime, default=datetime.now(timezone.utc))

    user = relationship("User")
    stock = relationship("Stock")
