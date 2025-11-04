"""
Pydantic schemas (DTOs) for BearBells backend.

Pydantic (used by FastAPI) validates incoming JSON bodies, and
serializes Python objects to JSON for responses.

Place this file at: backend/app/schemas.py
"""

# Standard library
from ast import Dict
from typing import Optional, List
from datetime import datetime

# Pydantic is the data-validation library used by FastAPI.
# BaseModel: the class you inherit to make schemas.
from pydantic import BaseModel, EmailStr, Field


# -----------------------------
# Token schemas (auth)
# -----------------------------
class Token(BaseModel):
    """
    Response returned when backend creates a JWT for the frontend.
    Example:
        {"access_token": "<jwt>", "token_type": "bearer"}
    """
    access_token: str
    token_type: str


class TokenData(BaseModel):
    """
    Data we might extract from a token. Used for typing/validation.
    'sub' (subject) will usually be the user id as a string.
    """
    sub: Optional[str] = None
    email: Optional[EmailStr] = None


# -----------------------------
# User schemas
# -----------------------------
class UserBase(BaseModel):
    """
    Shared user fields (for update/create). In our app,
    users generally come from Google OAuth, so we don't collect passwords.
    """
    email: EmailStr
    name: Optional[str] = None


class UserCreate(UserBase):
    """
    If in future we want to create users via API directly,
    extend this schema. For Google sign-in, we will mostly use UserOut.
    """
    google_id: Optional[str] = None


class UserOut(UserBase):
    """What we return to clients when we show user info"""
    id: int
    google_id: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        # orm_mode = True  # allow SQLAlchemy models to be returned directly
        from_attributes = True   # Changed from orm_mode = True


# -----------------------------
# Stock (master) schemas
# -----------------------------
class StockBase(BaseModel):
    """Basic stock attributes (used for create/update)."""
    symbol: str = Field(..., example="RELIANCE.NS")
    name: Optional[str] = None
    exchange: Optional[str] = None

    # Market data / fundamentals (optional)
    last_price: Optional[float] = None
    last_price_at: Optional[datetime] = None
    fifty_two_week_high: Optional[float] = None
    fifty_two_week_low: Optional[float] = None
    market_cap: Optional[float] = None
    pe_ratio: Optional[float] = None
    dividend_yield: Optional[float] = None
    sector: Optional[str] = None

class StockCreate(StockBase):
    """Input for adding a stock to master list (admin)."""
    pass

class StockUpdate(BaseModel):
    """Fields allowed in patch/update stock. All optional."""
    name: Optional[str] = None
    exchange: Optional[str] = None
    last_price: Optional[float] = None
    last_price_at: Optional[datetime] = None
    fifty_two_week_high: Optional[float] = None
    fifty_two_week_low: Optional[float] = None
    market_cap: Optional[float] = None
    pe_ratio: Optional[float] = None
    dividend_yield: Optional[float] = None
    sector: Optional[str] = None


class StockOut(StockBase):
    """Stock returned to client (includes cached price info)."""
    id: int
    last_price: Optional[float] = None
    last_price_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    class Config:
        # orm_mode = True
        from_attributes = True  # Changed from orm_mode = True


# -----------------------------
# Portfolio item schemas
# -----------------------------
class PortfolioItemBase(BaseModel):
    """
    Represents a user's interest in a stock (buy price + alert).
    We accept either stock_id or symbol from frontend (frontend can prefer using symbol).
    """
    stock_id: Optional[int] = None
    stock_symbol: Optional[str] = None  # alternative to stock_id
    buying_price: Optional[float] = None
    alert_price: Optional[float] = None
    quantity: Optional[float] = None
    note: Optional[str] = None
    enabled: Optional[bool] = True


class PortfolioItemCreate(PortfolioItemBase):
    """Fields required to create a portfolio item. We'll resolve symbol->stock_id server-side."""
    # at least one of stock_id or stock_symbol should be provided in server logic
    pass


class PortfolioItemUpdate(BaseModel):
    """Fields allowed when updating a portfolio item"""
    buying_price: Optional[float] = None
    alert_price: Optional[float] = None
    quantity: Optional[float] = None
    note: Optional[str] = None
    enabled: Optional[bool] = None


class PortfolioItemOut(BaseModel):
    """What we return to the client for a portfolio item"""
    id: int
    user_id: int
    stock: StockOut
    buying_price: Optional[float] = None
    alert_price: Optional[float] = None
    quantity: Optional[float] = None
    note: Optional[str] = None
    enabled: bool
    current_value: Optional[float] = None
    profit_loss: Optional[float] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        orm_mode = True


# -----------------------------
# Alerts
# -----------------------------
class AlertBase(BaseModel):
    """
    Alert model defines what triggers a notification.
    alert_type examples: "target" (>= threshold), "stop_loss" (<= threshold),
    "percent_change" (>= threshold% change), "custom".
    """
    stock_id: Optional[int] = None
    portfolio_item_id: Optional[int] = None  # optional link to portfolio item
    alert_type: str = Field(..., example="target")
    threshold: float = Field(..., example=1800.0)
    comparison: Optional[str] = Field("gte", example="gte")  # gte, lte, eq
    enabled: Optional[bool] = True


class AlertCreate(AlertBase):
    pass


class AlertUpdate(BaseModel):
    threshold: Optional[float] = None
    comparison: Optional[str] = None
    enabled: Optional[bool] = None


class AlertOut(AlertBase):
    """Alert returned to client, including id, user and timestamps."""
    id: int
    user_id: int
    stock: Optional[StockOut] = None
    portfolio_item_id: Optional[int] = None
    last_triggered_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    class Config:
        # orm_mode = True
        from_attributes = True  # Changed from orm_mode = True

class AlertTriggerLogOut(BaseModel):
    id: int
    alert_id: int
    triggered_at: datetime
    price_at_trigger: float

    class Config:
        # orm_mode = True
         from_attributes = True  # Changed from orm_mode = True


# -----------------------------
# Notification preferences
# -----------------------------
class NotificationPreferenceBase(BaseModel):
    email_enabled: Optional[bool] = True
    telegram_enabled: Optional[bool] = False
    percent_threshold: Optional[float] = 2.0


class NotificationPreferenceCreate(NotificationPreferenceBase):
    pass


class NotificationPreferenceOut(NotificationPreferenceBase):
    id: int
    user_id: int
    created_at: Optional[datetime] = None

    class Config:
        # orm_mode = True
         from_attributes = True  # Changed from orm_mode = True


# -----------------------------
# Telegram verification (for account linking)
# -----------------------------
class TelegramVerificationCreate(BaseModel):
    # server will generate the verification code; client can request it
    pass


class TelegramVerificationOut(BaseModel):
    id: int
    user_id: int
    verification_code: str
    chat_id: Optional[str] = None
    expires_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    class Config:
        # orm_mode = True
        from_attributes = True  # Changed from orm_mode = True


# -----------------------------
# Notification log / audit
# -----------------------------
class NotificationLogOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    method: str
    payload: Optional[str] = None
    success: bool
    error: Optional[str] = None
    sent_at: Optional[datetime] = None

    class Config:
        # orm_mode = True
        from_attributes = True  # Changed from orm_mode = True

# class ValuationMetrics(BaseModel):
#     pe_ratio: Optional[float] = None
#     sector_pe: Optional[float] = None
#     pb_ratio: Optional[float] = None
#     debt_to_equity: Optional[float] = None
#     roe: Optional[float] = None
#     eps: Optional[float] = None
#     dividend_yield: Optional[float] = None
#     market_cap: Optional[float] = None

# class TechnicalAnalysis(BaseModel):
#     trend: Optional[str] = None
#     rsi: Optional[float] = None
#     moving_averages: Optional[Dict] = None
#     support_levels: Optional[List[float]] = None
#     resistance_levels: Optional[List[float]] = None
#     volume_trend: Optional[str] = None

# class ValuationReport(BaseModel):
#     symbol: str
#     current_price: float
#     intrinsic_value: Optional[float] = None
#     valuation_status: str  # 'undervalued', 'fair', 'overvalued'
#     margin_of_safety: Optional[float] = None
#     upside_potential: Optional[float] = None
#     ai_confidence: float
#     valuation_metrics: ValuationMetrics
#     technical_analysis: TechnicalAnalysis
#     summary: str
#     recommendation: str  # 'strong_buy', 'buy', 'hold', 'sell', 'strong_sell'

# class StockReportCreate(BaseModel):
#     stock_symbol: str
#     report_type: str = "valuation"

# class StockReportOut(BaseModel):
#     id: int
#     user_id: int
#     stock: StockOut
#     report_type: str
#     analysis_data: Dict
#     generated_at: datetime
#     pdf_path: Optional[str] = None

#     class Config:
#         from_attributes = True

class WatchlistCreate(BaseModel):
    """
    Schema for adding a stock to user's watchlist.
    We only need stock_id for now (simple Option A).
    """
    stock_id: int


class WatchlistOut(BaseModel):
    """
    What we return to clients for watchlist items.
    Includes stock info so frontend can show details.
    """
    id: int
    user_id: int
    stock: StockOut
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class StockReportOut(BaseModel):
    id: int
    stock_id: int
    user_id: int
    report_text: str | None
    data_json: str | None
    created_at: datetime

    class Config:
        from_attributes = True