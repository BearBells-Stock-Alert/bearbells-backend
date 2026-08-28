# app/config.py
from dotenv import load_dotenv
import os

# Load environment variables from .env
load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

# 🔄 MULTI-SOURCE API KEYS
ALPHA_VANTAGE_API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY", "demo")
TWELVE_DATA_API_KEY = os.getenv("TWELVE_DATA_API_KEY", "demo")
FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY", "demo")

# Gmail Configuration (NEW)
GMAIL_SENDER_EMAIL = os.getenv("GMAIL_SENDER_EMAIL")
GMAIL_SENDER_PASSWORD = os.getenv("GMAIL_SENDER_PASSWORD")

RESEND_API_KEY = os.getenv("RESEND_API_KEY")
RESEND_SENDER_EMAIL = os.getenv("RESEND_SENDER_EMAIL", "BearBells <onboarding@resend.dev>")

# Telegram Configuration (NEW)
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_WEBHOOK_URL = os.getenv("TELEGRAM_WEBHOOK_URL", "")

# Alert Configuration (NEW)
ALERT_CHECK_INTERVAL = int(os.getenv("ALERT_CHECK_INTERVAL", "60"))

# 🕒 SMART SCHEDULING CONFIG
MARKET_OPEN_HOUR = 9   # 9:15 AM IST
MARKET_CLOSE_HOUR = 15 # 3:30 PM IST

# Timezone for market hours
MARKET_TIMEZONE = "Asia/Kolkata"

# Price update intervals (minutes)
PRICE_INTERVAL_MARKET_OPEN = 3    # During market hours
PRICE_INTERVAL_PRE_POST = 10      # Pre/Post market
PRICE_INTERVAL_MARKET_CLOSED = 60 # After market close
PRICE_INTERVAL_WEEKEND = 120      # Weekends

# Priority stocks limit
PRIORITY_STOCKS_LIMIT = 50

HF_TOKEN = os.getenv("HF_TOKEN") 
GROQ_TOKEN = os.getenv("GROQ_API_KEY")

# ============================================================================
# REDIS CACHING CONFIGURATION
# ============================================================================

# Cache TTL for successful price fetches (seconds)
# 180 seconds = 3 minutes (allows 5-min cycle with safety buffer)
PRICE_CACHE_SUCCESS_TTL = int(os.getenv("PRICE_CACHE_SUCCESS_TTL", "180"))

# Cache TTL for failed fetches (seconds)
# 30 seconds = quick retry on transient errors
PRICE_CACHE_FAILURE_TTL = int(os.getenv("PRICE_CACHE_FAILURE_TTL", "30"))

# Redis connection pool settings
REDIS_MAX_CONNECTIONS = int(os.getenv("REDIS_MAX_CONNECTIONS", "10"))
REDIS_SOCKET_TIMEOUT = int(os.getenv("REDIS_SOCKET_TIMEOUT", "5"))

# Price updater tuning
# 🚨 CRITICAL: Price updater tuning for Yahoo compliance
PRICE_BATCH_SIZE = int(os.getenv("PRICE_BATCH_SIZE", "20"))           # Reduced from 200
PRICE_MAX_WORKERS = int(os.getenv("PRICE_MAX_WORKERS", "2"))          # Reduced from 4
PRICE_RETRIES = int(os.getenv("PRICE_RETRIES", "2"))                  # Reduced from 3
PRICE_REQUEST_TIMEOUT = int(os.getenv("PRICE_REQUEST_TIMEOUT", "30")) # Increased from 10
PRICE_BACKOFF_BASE = float(os.getenv("PRICE_BACKOFF_BASE", "3.0"))    # Increased from 1.5
PRICE_BATCH_SLEEP = float(os.getenv("PRICE_BATCH_SLEEP", "2.0"))      # Increased from 0.1
PRICE_INTERVAL_MINUTES = int(os.getenv("PRICE_INTERVAL_MINUTES", "15")) # Increased from 3

#FIRSTOCK API Credentials
FIRSTOCK_USER_ID = os.getenv("FIRSTOCK_USER_ID")
FIRSTOCK_PASSWORD = os.getenv("FIRSTOCK_PASSWORD")
FIRSTOCK_API_KEY = os.getenv("FIRSTOCK_API_KEY")
FIRSTOCK_VENDOR_CODE = os.getenv("FIRSTOCK_VENDOR_CODE")
FIRSTOCK_TOTP_SECRET = os.getenv("FIRSTOCK_TOTP_SECRET")
FIRSTOCK_USER_ID = os.getenv("FIRSTOCK_USER_ID")

# WebSocket settings
FIRSTOCK_WS_URL = os.getenv("FIRSTOCK_WS_URL", "wss://socket.firstock.in/V2/ws")
FIRSTOCK_LOGIN_URL = os.getenv("FIRSTOCK_LOGIN_URL", "https://connect-go.thefirstock.tech/api/V5/login")
FIRSTOCK_RECONNECT_ATTEMPTS = int(os.getenv("FIRSTOCK_RECONNECT_ATTEMPTS", "5"))
FIRSTOCK_PING_INTERVAL = int(os.getenv("FIRSTOCK_PING_INTERVAL", "20"))
FIRSTOCK_PING_TIMEOUT = int(os.getenv("FIRSTOCK_PING_TIMEOUT", "10"))



# ============================================================================
# SETTINGS CLASS (NEW - Required by main.py)
# ============================================================================

class Settings:
    """Settings object for easy access to all configuration"""
    
    # Redis
    redis_url = REDIS_URL
    redis_max_connections = REDIS_MAX_CONNECTIONS
    
    # Google OAuth
    google_client_id = GOOGLE_CLIENT_ID
    google_client_secret = GOOGLE_CLIENT_SECRET
    
    # JWT
    jwt_secret_key = JWT_SECRET_KEY
    jwt_algorithm = JWT_ALGORITHM
    
    # API Keys
    alpha_vantage_api_key = ALPHA_VANTAGE_API_KEY
    twelve_data_api_key = TWELVE_DATA_API_KEY
    finnhub_api_key = FINNHUB_API_KEY
    
    # Gmail
    gmail_sender_email = GMAIL_SENDER_EMAIL
    gmail_sender_password = GMAIL_SENDER_PASSWORD
    
    # Telegram
    telegram_bot_token = TELEGRAM_BOT_TOKEN
    telegram_webhook_url = TELEGRAM_WEBHOOK_URL
    
    # Alerts
    alert_check_interval = ALERT_CHECK_INTERVAL
    
    # Market hours
    market_open_hour = MARKET_OPEN_HOUR
    market_close_hour = MARKET_CLOSE_HOUR
    market_timezone = MARKET_TIMEZONE
    
    # Price intervals
    price_interval_market_open = PRICE_INTERVAL_MARKET_OPEN
    price_interval_pre_post = PRICE_INTERVAL_PRE_POST
    price_interval_market_closed = PRICE_INTERVAL_MARKET_CLOSED
    price_interval_weekend = PRICE_INTERVAL_WEEKEND
    
    # Price cache
    price_cache_success_ttl = PRICE_CACHE_SUCCESS_TTL
    price_cache_failure_ttl = PRICE_CACHE_FAILURE_TTL
    
    # Price updater
    price_batch_size = PRICE_BATCH_SIZE
    price_max_workers = PRICE_MAX_WORKERS
    price_retries = PRICE_RETRIES
    price_request_timeout = PRICE_REQUEST_TIMEOUT
    price_backoff_base = PRICE_BACKOFF_BASE
    price_batch_sleep = PRICE_BATCH_SLEEP
    price_interval_minutes = PRICE_INTERVAL_MINUTES
    
    # Priority
    priority_stocks_limit = PRIORITY_STOCKS_LIMIT

    hf_token = HF_TOKEN
    groq_token = GROQ_TOKEN

    # Email - UPDATED FOR RESEND
    resend_api_key = RESEND_API_KEY
    resend_sender_email = RESEND_SENDER_EMAIL

    # Firstock WebSocket
    firstock_user_id = FIRSTOCK_USER_ID
    firstock_password = FIRSTOCK_PASSWORD
    firstock_api_key = FIRSTOCK_API_KEY
    firstock_vendor_code = FIRSTOCK_VENDOR_CODE
    firstock_totp_secret = FIRSTOCK_TOTP_SECRET
    firstock_ws_url = FIRSTOCK_WS_URL
    firstock_login_url = FIRSTOCK_LOGIN_URL
    firstock_reconnect_attempts = FIRSTOCK_RECONNECT_ATTEMPTS
    firstock_ping_interval = FIRSTOCK_PING_INTERVAL
    firstock_ping_timeout = FIRSTOCK_PING_TIMEOUT



# Create the settings instance (this is what main.py imports)
settings = Settings()