# BearBells Backend - Comprehensive Documentation

> **BearBells** is an intelligent stock tracking, alert, and portfolio analytics backend built specifically for Indian financial markets (NSE/BSE). It features real-time live price streaming via Firstock WebSocket / SDK, automated stop-loss tracking, AI-powered equity research report generation, and multi-channel notifications (Resend Email & Telegram).

---

## Table of Contents

1. [System Architecture & Tech Stack](#system-architecture--tech-stack)
2. [Project Directory Structure](#project-directory-structure)
3. [Prerequisites & System Requirements](#prerequisites--system-requirements)
4. [Environment Configuration (.env)](#environment-configuration-env)
5. [Step-by-Step Setup & Startup Commands](#step-by-step-setup--startup-commands)
   - [Local Development Setup](#1-local-development-setup)
   - [Firstock Authentication & SDK Verification](#2-firstock-authentication--sdk-verification)
   - [Database Table Setup & Migrations](#3-database-table-setup--migrations)
   - [Stock Data Seeding & Import](#4-stock-data-seeding--import)
   - [Running the Application Server](#5-running-the-application-server)
   - [Running Background Tasks & Tests](#6-running-background-tasks--tests)
6. [Core Modules & Subsystems](#core-modules--subsystems)
   - [Firstock Real-Time WebSocket & SDK Price Streaming Engine](#firstock-real-time-websocket--sdk-price-streaming-engine)
   - [Price Fetcher & Cache Subsystem (Fallback Poller)](#price-fetcher--cache-subsystem)
   - [Alert Engine & 4-Hour Anti-Spam Cooldown](#alert-engine--4-hour-anti-spam-cooldown)
   - [Automated Portfolio Stop-Loss System](#automated-portfolio-stop-loss-system)
   - [Telegram Polling & Account Linking Service](#telegram-polling--account-linking-service)
   - [AI Equity Research Report Engine](#ai-equity-research-report-engine)
7. [Database Schema & Data Models](#database-schema--data-models)
8. [Comprehensive API Reference](#comprehensive-api-reference)
   - [Authentication & User Management](#1-authentication--users-apiusers)
   - [Stocks API](#2-stocks-stocks)
   - [Portfolio Management API](#3-portfolio-portfolio)
   - [Stock Alerts API](#4-alerts-alerts)
   - [Telegram Integration API](#5-telegram-telegram)
   - [Watchlist API](#6-watchlist-watchlist)
   - [AI Stock Reports API](#7-stock-reports-reportsymbol)
   - [WebSocket & Firstock Testing API](#8-websocket--firstock-testing-api-websocket-test)
   - [System, Diagnostic & Admin Endpoints](#9-system-diagnostics--admin-endpoints)
9. [Deployment Guide (Production / Render)](#deployment-guide-production--render)
10. [Troubleshooting & FAQ](#troubleshooting--faq)

---

## System Architecture & Tech Stack

```
                     ┌────────────────────────────────────────┐
                     │          Frontend Application          │
                     │ (Next.js / React / Mobile / Postman)   │
                     └───────────────────┬────────────────────┘
                                         │ HTTPS / REST
                                         ▼
                     ┌────────────────────────────────────────┐
                     │        FastAPI Application Server      │
                     │  (Uvicorn ASGI, CORS, JWT Auth Bearer) │
                     └───────┬──────────────┬──────────────┬──┘
                             │              │              │
             ┌───────────────┘              │              └───────────────┐
             ▼                              ▼                              ▼
┌─────────────────────────┐   ┌──────────────────────────┐   ┌─────────────────────────┐
│     MySQL Database      │   │       Redis Cache        │   │    APScheduler Engine   │
│  (SQLAlchemy 2.0 ORM    │   │  (Live Prices, Metadata, │   │  (Fallback Price Sync   │
│   & Alembic Migrations) │   │   TTL-based Invalidation)│   │   & Alert Evaluator)    │
└─────────────────────────┘   └─────────────▲────────────┘   └─────────────┬───────────┘
                                            │                              │
                    ┌───────────────────────┴──────────────────────────────┘
                    ▼
 ┌─────────────────────────────────────────────────────────────────────────────────────┐
 │                                External Integrations                                │
 ├──────────────────────────┬──────────────────────────┬───────────────────────────────┤
 │ 📈 Market Data & Feeds   │ 🤖 AI Intelligence       │ 🔔 Notifications              │
 │ • Firstock WebSocket/SDK │ • Groq Llama 3.1-8B      │ • Resend API (HTML Email)     │
 │   (Primary Live Ticks)   │ • HuggingFace Inference  │ • Telegram Polling & Webhook  │
 │ • Yahoo Finance (Backup) │                          │                               │
 │ • Screener.in Scraping   │                          │                               │
 └──────────────────────────┴──────────────────────────┴───────────────────────────────┘
```

### Key Technologies
- **Framework**: [FastAPI](https://fastapi.tiangolo.com/) (Python 3.10+) with Pydantic v2 DTOs.
- **Real-Time Market Data**: [TheFirstock SDK](https://pypi.org/project/thefirstock/) (v4.1.0) & WebSockets (`websockets`, `aiohttp`, `pyotp` for TOTP 2FA).
- **Database ORM**: [SQLAlchemy 2.0](https://www.sqlalchemy.org/) connecting to MySQL (e.g., Aiven Cloud MySQL / Local MySQL).
- **Database Migrations**: [Alembic](https://alembic.sqlalchemy.org/).
- **Caching**: [Redis](https://redis.io/) (asyncio client) for ultra-low-latency stock price lookups.
- **Scheduling**: [APScheduler](https://apscheduler.readthedocs.io/) for cron and interval jobs (fallback polling & background alert evaluation).
- **Authentication**: Google OAuth 2.0 + JWT (`python-jose`, `passlib`, `bcrypt`).
- **External Scraping / Fallback**: `aiohttp`, `requests`, `beautifulsoup4`, `yfinance`.
- **AI & NLP**: `groq` SDK (`llama-3.1-8b-instant`), HuggingFace Inference API (`mistralai/Mistral-7B-Instruct-v0.1`).
- **Notifications**: Resend API (`resend` SDK), Telegram Bot API.

---

## Project Directory Structure

```
bearbells-backend/
├── alembic/                      # Alembic database migration scripts
│   ├── env.py                    # Migration runtime environment
│   ├── script.py.mako            # Migration template
│   └── versions/                 # Versioned migration revision files
├── alembic.ini                   # Alembic configuration
├── app/                          # Core application package
│   ├── crud/                     # Data Access Layer (CRUD queries)
│   │   ├── alerts.py             # Alert operations
│   │   ├── portfolio.py          # Portfolio manipulation & calculations
│   │   ├── stocks.py             # Stock symbols & batch price updates
│   │   └── watchlist.py          # Watchlist CRUD
│   ├── routers/                  # API Route Controllers
│   │   ├── alert_router.py       # Stock price alerts & notification logs
│   │   ├── portfolio_router.py   # Portfolio & automatic stop-loss endpoints
│   │   ├── report_router.py      # Stock valuation & research reports
│   │   ├── stock_router.py       # Stock search & price metadata
│   │   ├── telegram_router.py    # Telegram linking & verification code
│   │   ├── watchlist_router.py   # User watchlists
│   │   └── websocket_test_router.py # Firstock WebSocket testing & simulation endpoints
│   ├── services/                 # Business logic & 3rd-party integrations
│   │   ├── auto_alert_service.py # Auto stop-loss generator on stock purchase
│   │   ├── firstock_sdk_service.py # Official Firstock SDK manager & tick ingestion
│   │   ├── firstock_websocket_service.py # Native async Firstock WebSocket client
│   │   ├── groq_service.py       # Groq AI report formatting
│   │   ├── huggingface_service.py# HuggingFace fallback formatting
│   │   ├── market_hours.py       # Indian market trading hours logic (IST)
│   │   ├── notification_service.py # Multi-channel dispatch (Resend + Telegram)
│   │   ├── nse_service.py        # NSE symbol parsing utilities
│   │   ├── price_fetcher.py      # Legacy price fetcher
│   │   ├── report_service.py     # Fundamentals aggregation & valuation scoring
│   │   ├── robust_price_fetcher.py # Yahoo Finance resilient batch fetcher (fallback)
│   │   ├── screener_service.py   # Screener.in web scraping (ROE, ROCE, Debt)
│   │   ├── stock_data_service.py # Stock metadata consolidation
│   │   ├── symbol_seeder.py      # Master stock symbols initializer
│   │   ├── telegram_polling_service.py # Long-polling daemon for Telegram bot
│   │   └── yahoo_finance_source.py     # Yahoo chart API client with rate-limits
│   ├── tasks/                    # Background scheduler tasks
│   │   ├── alert_checker.py      # Background alert evaluator with cooldown
│   │   └── price_updater.py      # Stale-first & rotating batch price updater (fallback)
│   ├── tests/                    # Test suites
│   │   ├── test_alert_system.py  # Alert check tests
│   │   ├── test_database.py      # DB connection checks
│   │   └── test_quote_api.py     # Price fetcher tests
│   ├── auth.py                   # JWT creation, decoding & FastAPI OAuth2 dependencies
│   ├── cache.py                  # Redis client lifecycle & hash cache operations
│   ├── config.py                 # Pydantic & environment variable configuration
│   ├── create_tables.py          # Standalone table initializer script
│   ├── create_tables_final.py    # Direct table sync script
│   ├── database.py               # SQLAlchemy engine & SessionLocal factory
│   ├── main.py                   # FastAPI app entry point & lifespan manager
│   ├── models.py                 # SQLAlchemy declarative ORM models
│   ├── report_cache.py           # In-memory/file report caching
│   ├── routes_users.py           # Google OAuth callback & /me endpoint
│   └── schemas.py                # Pydantic schemas (request/response DTOs)
├── config.json                   # Firstock SDK generated runtime session tokens
├── direct_db_import_fixed.py     # Direct batch MySQL importer from JSON
├── export_stocks.py              # Export master stocks from database to JSON
├── import_stocks.py              # HTTP batch importer for testing endpoints
├── requirements.txt              # Production and development dependencies
├── stocks_export.json            # Master dataset of 1000+ Indian stocks
├── test_endpoints.py             # Quick health verification script
├── test_env.py                   # Environment variable loading validator
├── test_firstock_login.py        # Direct test for Firstock login & TOTP
└── test_get_jkey.py              # Firstock jKey (susertoken) retriever script
```

---

## Prerequisites & System Requirements

Before running the backend, make sure you have the following installed:

- **Python**: `3.10` or higher (`python3 --version`)
- **MySQL Database Server**: `MySQL 8.0+` or `MariaDB 10.5+` (or a managed cloud database such as Aiven MySQL, AWS RDS)
- **Redis Server**: `Redis 6.0+` (local instance or cloud Redis e.g., Upstash / Redis Cloud)
- **Firstock Brokerage Account**: With API Key, Vendor Code & 2FA TOTP configured
- **Git**: Installed and configured

---

## Environment Configuration (.env)

Create a `.env` file in the root directory of the project:

```bash
touch .env
```

Paste and customize the following environment variables:

```env
# ==============================================================================
# ENVIRONMENT & RUNTIME
# ==============================================================================
ENVIRONMENT=development
PORT=8000
FRONTEND_URL=http://localhost:3000

# ==============================================================================
# DATABASE CONNECTION (MySQL)
# Format: mysql+pymysql://<USER>:<PASSWORD>@<HOST>:<PORT>/<DATABASE>
# ==============================================================================
DATABASE_URL=mysql+pymysql://avnadmin:your_password@your-mysql-host.com:18981/defaultdb

# ==============================================================================
# REDIS CACHE
# ==============================================================================
REDIS_URL=redis://localhost:6379/0
REDIS_MAX_CONNECTIONS=10
REDIS_SOCKET_TIMEOUT=5
PRICE_CACHE_SUCCESS_TTL=180
PRICE_CACHE_FAILURE_TTL=30

# ==============================================================================
# FIRSTOCK REAL-TIME WEBSOCKET & BROKER API (Primary Live Market Data Stream)
# Obtain credentials from Firstock Developer Portal (thefirstock.com)
# ==============================================================================
FIRSTOCK_USER_ID=your_firstock_user_id
FIRSTOCK_PASSWORD=your_firstock_password
FIRSTOCK_API_KEY=your_firstock_api_key
FIRSTOCK_VENDOR_CODE=your_firstock_vendor_code
FIRSTOCK_TOTP_SECRET=your_totp_secret_key_base32
FIRSTOCK_WS_URL=wss://socket.firstock.in/V2/ws
FIRSTOCK_LOGIN_URL=https://connect-go.thefirstock.tech/api/V5/login
FIRSTOCK_RECONNECT_ATTEMPTS=5
FIRSTOCK_PING_INTERVAL=20
FIRSTOCK_PING_TIMEOUT=10

# ==============================================================================
# JWT AUTHENTICATION & SECURITY
# Generate SECRET_KEY with: openssl rand -hex 32
# ==============================================================================
SECRET_KEY=your_super_secret_jwt_key_here
JWT_SECRET_KEY=your_super_secret_jwt_key_here
ALGORITHM=HS256
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440
REFRESH_TOKEN_EXPIRE_DAYS=7

# ==============================================================================
# GOOGLE OAUTH 2.0 (Google Cloud Console Credentials)
# ==============================================================================
GOOGLE_CLIENT_ID=your-google-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-google-client-secret
GOOGLE_REDIRECT_URI=http://localhost:8000/api/users/google-auth

# ==============================================================================
# EMAIL NOTIFICATIONS (Resend API - Recommended)
# ==============================================================================
RESEND_API_KEY=re_123456789_your_resend_api_key
RESEND_SENDER_EMAIL=BearBells <onboarding@resend.dev>

# Optional Legacy Gmail SMTP (Render blocks port 587; use Resend in cloud)
GMAIL_SENDER_EMAIL=your_email@gmail.com
GMAIL_SENDER_PASSWORD=your_gmail_app_password

# ==============================================================================
# TELEGRAM BOT INTEGRATION
# Obtain token from @BotFather on Telegram
# ==============================================================================
TELEGRAM_BOT_TOKEN=123456789:ABCdefGhIJKlmNoPQRsTUVwxyZ
TELEGRAM_WEBHOOK_URL=

# ==============================================================================
# AI INTELLIGENCE & LLM APIS (Stock Research Reports)
# ==============================================================================
GROQ_API_KEY=gsk_your_groq_api_token
HF_TOKEN=hf_your_huggingface_access_token

# ==============================================================================
# EXTERNAL MARKET DATA KEYS (Optional fallback sources)
# ==============================================================================
ALPHA_VANTAGE_API_KEY=demo
TWELVE_DATA_API_KEY=demo
FINNHUB_API_KEY=demo

# ==============================================================================
# FALLBACK PRICE UPDATER & SCHEDULER TUNING (Yahoo Finance / APScheduler)
# ==============================================================================
ALERT_CHECK_INTERVAL=60
PRICE_BATCH_SIZE=20
PRICE_MAX_WORKERS=2
PRICE_RETRIES=2
PRICE_REQUEST_TIMEOUT=30
PRICE_BACKOFF_BASE=3.0
PRICE_BATCH_SLEEP=2.0
PRICE_INTERVAL_MINUTES=15
```

---

## Step-by-Step Setup & Startup Commands

### 1. Local Development Setup

#### Step 1.1: Clone Repository & Navigate
```bash
git clone https://github.com/prithvimanoj/bearbells-backend.git
cd bearbells-backend
```

#### Step 1.2: Create and Activate Virtual Environment
```bash
# Create virtual environment named .venv
python3 -m venv .venv

# Activate on macOS / Linux:
source .venv/bin/activate

# (Or on Windows PowerShell:)
# .\.venv\Scripts\Activate.ps1
```

#### Step 1.3: Install Dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

---

### 2. Firstock Authentication & SDK Verification

Before starting the server, verify that your Firstock credentials and automated TOTP token generation work:

#### Step 2.1: Test Firstock Login & TOTP Generation
```bash
python test_firstock_login.py
```

#### Step 2.2: Retrieve and Inspect jKey (susertoken)
```bash
python test_get_jkey.py
```
*This validates your User ID, SHA-256 hashed password, and TOTP key against Firstock's authentication API and generates a `config.json` session file.*

---

### 3. Database Table Setup & Migrations

You can initialize database tables using either **SQLAlchemy metadata sync** or **Alembic migrations**:

#### Option A: Initialize Database Tables via Python script (Recommended for fast dev setup)
```bash
python -m app.create_tables
```

#### Option B: Run Alembic Migrations
```bash
# Run all pending migrations up to latest version
alembic upgrade head
```

*To create a new migration after updating models.py:*
```bash
alembic revision --autogenerate -m "describe_changes"
alembic upgrade head
```

---

### 4. Stock Data Seeding & Import

The project includes `stocks_export.json` containing 1000+ Indian stock symbols and metadata.

#### Direct Database Import (Fastest & direct to MySQL):
```bash
python direct_db_import_fixed.py
```

#### HTTP Endpoint Import (Tests REST API route):
```bash
python import_stocks.py
```

---

### 5. Running the Application Server

#### Standard Development Server (with hot reload enabled):
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

#### Alternative Direct Runner:
```bash
python -m app.main
```

Once started:
- **Interactive Swagger UI**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc UI**: [http://localhost:8000/redoc](http://localhost:8000/redoc)
- **API Root / Health Check**: [http://localhost:8000/](http://localhost:8000/)
- **WebSocket Diagnostics**: [http://localhost:8000/debug-websocket](http://localhost:8000/debug-websocket)

---

### 6. Running Background Tasks & Tests

#### Run Unit & Integration Tests:
```bash
# Run all tests
pytest

# Test alert checking system specifically
python -m app.tasks.alert_checker

# Test price fetcher manually
python -m app.tests.test_quote_api

# Run endpoints smoke test
python test_endpoints.py
```

---

## Core Modules & Subsystems

### Firstock Real-Time WebSocket & SDK Price Streaming Engine
- Located in `app.services.firstock_sdk_service.py`, `app.services.firstock_websocket_service.py`, and `app.routers.websocket_test_router.py`.
- **Authentication & TOTP**:
  - Automatically computes the SHA-256 hash of `FIRSTOCK_PASSWORD`.
  - Generates live 6-digit Time-based One-Time Passwords using `pyotp.TOTP(FIRSTOCK_TOTP_SECRET)`.
  - Sends a secure authentication request to Firstock API (`https://api.firstock.in/V1/login`) to acquire a session token (`susertoken` / `jKey`), writing it into `config.json`.
- **Live WebSocket Streaming**:
  - Connects to the Firstock low-latency WebSocket gateway (`wss://socket.firstock.in/V2/ws`).
  - Upon server startup, the lifespan manager queries the database and **subscribes in batches of 50 to all stock symbols** (`NSE:TOKEN` or `NSE:SYMBOL`).
- **Tick Ingestion & Unit Normalization**:
  - Receives live tick messages containing `i_last_traded_price`, `i_high_price`, `i_low_price`, `i_volume_traded_today`, `i_feed_time`, `i_last_trade_time`, `i_open_interest`, and `i_closing_price`.
  - **Paise to Rupee Conversion**: Normalizes prices from Firstock paise format to Indian Rupees (`price / 100`).
- **Real-Time Redis Updates**:
  - Sets the live price in the `stocks:prices` Redis hash (`clean_symbol -> price_in_rupees`).
  - Updates the tick timestamp in `stocks:prices_ts`.
  - Caches metadata (high, low, volume, open interest, last updated) in `stocks:meta:<symbol>` with an automatic TTL refresh of 180 seconds.
- **Heartbeat & Resilient Auto-Reconnection**:
  - Runs a 30-second periodic heartbeat monitor.
  - Employs exponential backoff reconnection if the socket drops.

### Price Fetcher & Cache Subsystem (Fallback Poller)
- **Resilient Fallback Mode**: If Firstock credentials are not supplied or the SDK fails to connect, the system falls back to the APScheduler + Yahoo Finance chart API poller.
- **Yahoo Finance Chart API (`YahooFinanceSource`)**: Fetches quotes with randomized user-agents and intelligent backoff to prevent HTTP 429 rate-limits.
- **Dynamic Scheduler (`app.tasks.price_updater`)**:
  - **Stale-First Strategy**: Prioritizes symbols that have never been fetched or haven't been updated in over 2 hours.
  - **Rotating Batch Strategy**: Rotates through master stocks list so all symbols receive periodic refresh cycles.

### Alert Engine & 4-Hour Anti-Spam Cooldown
- Located in `app.tasks.alert_checker.py` and `app.services.notification_service.py`.
- Compares active user alerts (`target`, `stop_loss`, `percent_change`, `52w_high`, `52w_low`) against live prices streamed into Redis.
- **4-Hour Cooldown Window (`ALERT_COOLDOWN_HOURS = 4`)**: When an alert is triggered, it enters a 4-hour cooldown period to prevent flooding users with redundant emails/messages during market volatility.

### Automated Portfolio Stop-Loss System
- Located in `app.services.auto_alert_service.py`.
- Whenever a user adds a purchase into their portfolio (e.g., 10 shares of `TCS.NS` at ₹3,500), the system **automatically creates a `stop_loss_auto` alert** set to trigger if the price drops $\le$ ₹3,500.
- If the user modifies their purchase buying price, the auto-stop-loss threshold is automatically updated to match.
- Deleting the portfolio position automatically deletes the linked auto-stop-loss alert.

### Telegram Polling & Account Linking Service
- **Interactive Verification**:
  1. User starts conversation with the BearBells Telegram Bot (`/start`).
  2. Bot issues a unique 6-digit numeric verification code (e.g., `481920`).
  3. User inputs the code in the BearBells frontend or calls `POST /telegram/verify-code?user_id=X&code=481920`.
  4. Account is verified and linked permanently to the user's account.
- **Long-Polling Daemon (`TelegramPollingService`)**:
  - Runs in a background daemon thread initiated on server startup.
  - Features instance conflict detection and graceful teardown during server restarts.

### AI Equity Research Report Engine
- Located in `app.services.report_service.py`.
- Scrapes fundamental balance-sheet metrics from Screener.in (ROE, ROCE, Debt-to-Equity, Promoter Holding, FII/DII stakes).
- Computes deterministic quality scores (0–100) and valuation assessments (Undervalued / Fair / Overvalued / Strong Buy / Avoid).
- Passes the draft report to **Groq AI (`llama-3.1-8b-instant`)** or **HuggingFace** to rewrite it into a structured investment note.

---

## Database Schema & Data Models

```mermaid
erDiagram
    USERS ||--o{ PORTFOLIO_ITEMS : owns
    USERS ||--o{ ALERTS : creates
    USERS ||--o{ WATCHLIST : tracks
    USERS ||--o{ NOTIFICATION_LOGS : logs
    USERS ||--o| TELEGRAM_ACCOUNTS : links
    USERS ||--o| NOTIFICATION_PREFERENCES : configures
    USERS ||--o{ STOCK_REPORTS : generates
    
    STOCKS ||--o{ PORTFOLIO_ITEMS : referenced_in
    STOCKS ||--o{ ALERTS : monitored_by
    STOCKS ||--o{ WATCHLIST : listed_in
    
    PORTFOLIO_ITEMS ||--o{ ALERTS : triggers_stop_loss
    ALERTS ||--o{ ALERT_TRIGGER_LOGS : logs_triggers
```

### Table Descriptions:
1. **`users`**: User records with Google OAuth identifiers (`google_id`, `email`, `name`).
2. **`stocks`**: Master list of stocks (`symbol`, `name`, `exchange`, `last_price`, `last_price_at`, `fifty_two_week_high`, `fifty_two_week_low`, `market_cap`, `pe_ratio`, `dividend_yield`, `sector`).
3. **`portfolio_items`**: User portfolio purchases (`user_id`, `stock_id`, `buying_price`, `quantity`, `note`, `current_value`, `profit_loss`, `enabled`).
4. **`alerts`**: Price alert rules (`user_id`, `stock_id`, `portfolio_item_id`, `alert_type`, `threshold`, `comparison`, `enabled`, `last_triggered_at`).
5. **`alert_trigger_logs`**: Historical audit log of every alert firing (`alert_id`, `price_at_trigger`, `triggered_at`).
6. **`telegram_accounts`**: Linked Telegram account metadata (`user_id`, `telegram_user_id`, `chat_id`, `is_verified`, `verified_at`).
7. **`telegram_verifications`**: Ephemeral 6-digit verification codes for linking Telegram (`user_id`, `verification_code`, `chat_id`, `is_used`, `expires_at`).
8. **`notification_preferences`**: Channel configuration per user (`email_enabled`, `telegram_enabled`, `percent_threshold`, `quiet_hours_start`, `quiet_hours_end`).
9. **`notification_logs`**: Outgoing notification audit trail (`user_id`, `alert_id`, `channel`, `recipient`, `success`, `error_message`, `subject`, `message_preview`).
10. **`watchlist`**: Simple stock watchlist entries (`user_id`, `stock_id`, `created_at`).
11. **`stock_reports`**: Cached AI valuation and equity research reports (`user_id`, `stock_id`, `report_text`, `data_json`).

---

## Comprehensive API Reference

### 1. Authentication & Users (`/api/users`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/users/login-url` | Generate Google OAuth 2.0 authorization URL | No |
| `GET` | `/api/users/google-auth` | OAuth callback to exchange authorization code for JWT | No |
| `GET` | `/api/users/me` | Fetch logged-in user profile | **Bearer JWT** |

---

### 2. Stocks (`/stocks`)

| Method | Endpoint | Description | Query Parameters / Body |
| :--- | :--- | :--- | :--- |
| `GET` | `/stocks/` | Paginated list of stocks with cached live prices | `skip=0`, `limit=100` |
| `GET` | `/stocks/search` | Search stocks by symbol or company name | `query=TCS`, `limit=50` |
| `GET` | `/stocks/{symbol}` | Get detailed stock quote, fundamentals & metadata | `symbol=RELIANCE.NS` |

---

### 3. Portfolio (`/portfolio`)

| Method | Endpoint | Description | Request / Query |
| :--- | :--- | :--- | :--- |
| `POST` | `/portfolio/?user_id={id}` | Add stock purchase (**Auto-creates stop-loss alert**) | JSON: `{ "stock_symbol": "INFY.NS", "buying_price": 1850.0, "quantity": 10, "note": "Tech DIP" }` |
| `GET` | `/portfolio/?user_id={id}` | Fetch all portfolio items for a user | `user_id={id}` |
| `GET` | `/portfolio/summary?user_id={id}` | Overall portfolio value, P&L (₹ & %), risk status | `user_id={id}` |
| `GET` | `/portfolio/in-loss?user_id={id}` | List positions currently below purchase price | `user_id={id}` |
| `PATCH` | `/portfolio/{item_id}?user_id={id}` | Update quantity or buying price (auto-syncs stop loss) | JSON: `{ "quantity": 20, "buying_price": 1820.0 }` |
| `DELETE` | `/portfolio/{item_id}?user_id={id}` | Delete portfolio item & its auto stop-loss alert | `item_id={id}` |
| `GET` | `/portfolio/{item_id}/auto-alert?user_id={id}` | Inspect auto stop-loss alert linked to position | `item_id={id}` |
| `POST` | `/portfolio/{item_id}/auto-alert/toggle` | Enable or disable auto stop-loss alert | `item_id={id}&enabled=true` |
| `POST` | `/portfolio/bulk/enable-auto-alerts` | Retroactively generate auto-alerts for existing items | `user_id={id}` |
| `GET` | `/portfolio/at-risk-analysis?user_id={id}` | Risk exposure analysis & strategic suggestions | `user_id={id}` |
| `GET` | `/portfolio/users/` | List all available users (testing helper) | None |

---

### 4. Alerts (`/alerts`)

| Method | Endpoint | Description | Request / Query |
| :--- | :--- | :--- | :--- |
| `POST` | `/alerts/?user_id={id}` | Create manual alert (`target`, `stop_loss`, `52w_high`, etc.) | JSON: `{ "stock_id": 1, "alert_type": "target", "threshold": 2600.0, "comparison": "gte" }` |
| `GET` | `/alerts/?user_id={id}` | List all alerts for user | `enabled_only=true` |
| `GET` | `/alerts/{alert_id}?user_id={id}` | Fetch single alert by ID | `alert_id={id}` |
| `PATCH` | `/alerts/{alert_id}?user_id={id}` | Update alert threshold or active status | JSON: `{ "threshold": 2700.0, "enabled": true }` |
| `DELETE` | `/alerts/{alert_id}?user_id={id}` | Delete alert | `alert_id={id}` |
| `GET` | `/alerts/triggers/history` | Audit log of past alert executions | `user_id={id}`, `limit=50` |
| `GET` | `/alerts/cooldown-status/{alert_id}` | Check if alert is in 4-hour cooldown | `alert_id={id}` |
| `POST` | `/alerts/check-all` | Manually run alert evaluation cycle | None |
| `POST` | `/alerts/preferences/?user_id={id}` | Set notification preferences (Email/Telegram) | JSON: `{ "email_enabled": true, "telegram_enabled": true }` |
| `GET` | `/alerts/preferences/?user_id={id}` | Get notification preferences | `user_id={id}` |
| `POST` | `/alerts/test-telegram?user_id={id}` | Send test alert via Telegram | `user_id={id}` |
| `POST` | `/alerts/test-email?user_id={id}` | Send test alert via Email | `user_id={id}` |

---

### 5. Telegram (`/telegram`)

| Method | Endpoint | Description | Request / Query |
| :--- | :--- | :--- | :--- |
| `POST` | `/telegram/verify-code` | Link Telegram by submitting 6-digit bot code | `user_id=1&code=123456` |
| `GET` | `/telegram/account` | Get linked Telegram account details | `user_id=1` |
| `GET` | `/telegram/status` | Check if Telegram is linked and verified | `user_id=1` |
| `DELETE` | `/telegram/account` | Unlink Telegram account | `user_id=1` |
| `POST` | `/telegram/test-message` | Send test verification message | `user_id=1` |

---

### 6. Watchlist (`/watchlist`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `POST` | `/watchlist/` | Add stock to user watchlist | **Bearer JWT** (JSON: `{ "stock_id": 5 }`) |
| `GET` | `/watchlist/` | Fetch user's watchlisted stocks | **Bearer JWT** |
| `DELETE` | `/watchlist/{stock_id}` | Remove stock from watchlist | **Bearer JWT** |

---

### 7. Stock Reports (`/report/{symbol}`)

| Method | Endpoint | Description | Example |
| :--- | :--- | :--- | :--- |
| `GET` | `/report/{symbol}` | Generate AI Equity Research report (Groq / HuggingFace) | `GET /report/TCS.NS` |

---

### 8. WebSocket & Firstock Testing API (`/websocket-test`)

| Method | Endpoint | Description | Request / Query |
| :--- | :--- | :--- | :--- |
| `GET` | `/websocket-test/status` | Get WebSocket connection status, SDK version & subscribed count | None |
| `POST` | `/websocket-test/connect` | Manually initiate Firstock WebSocket connection & auto-subscribe | None |
| `POST` | `/websocket-test/disconnect` | Manually close WebSocket connection | None |
| `POST` | `/websocket-test/subscribe` | Subscribe to comma-separated symbols | `symbols=NSE:26000,NSE:2885` |
| `POST` | `/websocket-test/unsubscribe` | Unsubscribe from comma-separated symbols | `symbols=NSE:26000,NSE:2885` |
| `POST` | `/websocket-test/subscribe-all` | Batch-subscribe to all stocks in the database (50/batch) | None |
| `GET` | `/websocket-test/data` | Check live Redis price, timestamp & freshness (<30s) for a symbol | `symbol=NSE:26000` |
| `GET` | `/websocket-test/all-data` | List all cached stock prices in Redis | `limit=20` (1-100) |
| `POST` | `/websocket-test/simulate` | Inject simulated price into Redis & trigger immediate alert evaluation | `symbol=NSE:26000&price=2600.0` |
| `GET` | `/websocket-test/stocks` | Search available database stocks for testing | `search=INFY&limit=50` |
| `GET` | `/websocket-test/config` | View Firstock WebSocket configuration & connection parameters | None |

---

### 9. System, Diagnostics & Admin Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | API status message |
| `GET` | `/test-db` | Verify live database connectivity |
| `GET` | `/debug-websocket` | Check Firstock WebSocket connection status & subscribed preview |
| `GET` | `/debug-credentials` | Verify presence of Firstock API credentials in environment |
| `POST` | `/websocket/subscribe` | Subscribe to symbols via root diagnostic endpoint (`?symbols=...`) |
| `POST` | `/websocket/unsubscribe` | Unsubscribe from symbols via root diagnostic endpoint (`?symbols=...`) |
| `POST` | `/trigger-price-update` | Trigger fallback price update in background worker |
| `GET` | `/update-status` | View fallback price update progress & rotating state |
| `GET` | `/scheduler-status` | Check APScheduler status & upcoming execution times |
| `GET` | `/alert-status` | Check alert counts, active cooldowns & statistics |
| `POST` | `/test-resend-email` | Verify Resend API email delivery (`?email=user@example.com`) |
| `GET` | `/rotation-info` | Inspect next 50 stocks scheduled in the rotating batch |
| `GET` | `/debug-telegram-polling` | Check Telegram polling daemon thread status |
| `POST` | `/start-telegram-polling` | Manually restart Telegram polling daemon |
| `POST` | `/create-tables` | One-time table creator for deployment |

---

## Deployment Guide (Production / Render)

### 1. Build & Start Commands
- **Build Command**:
  ```bash
  pip install --upgrade pip && pip install -r requirements.txt
  ```
- **Start Command**:
  ```bash
  uvicorn app.main:app --host 0.0.0.0 --port $PORT
  ```

### 2. Environment Variables in Production
Ensure all production keys (`DATABASE_URL`, `REDIS_URL`, `JWT_SECRET_KEY`, `FIRSTOCK_USER_ID`, `FIRSTOCK_PASSWORD`, `FIRSTOCK_API_KEY`, `FIRSTOCK_VENDOR_CODE`, `FIRSTOCK_TOTP_SECRET`, `RESEND_API_KEY`, `TELEGRAM_BOT_TOKEN`, `GROQ_API_KEY`) are set in your deployment environment with `ENVIRONMENT=production`.

### 3. Database Initialization on Deploy
On initial setup, trigger `POST /create-tables` or execute `alembic upgrade head` through your deployment console to ensure all schema tables exist.

---

## Troubleshooting & FAQ

#### Q1: How does Firstock WebSocket authentication work?
- Firstock authentication uses a combination of User ID, SHA-256 hashed password, API Key, Vendor Code, and a dynamically generated 6-digit TOTP (Time-based One-Time Password) from `FIRSTOCK_TOTP_SECRET`.
- When valid, Firstock returns a `susertoken` (also known as `jKey`). The SDK stores this in `config.json` and authenticates the WebSocket feed.
- You can test authentication anytime using `python test_firstock_login.py` or `python test_get_jkey.py`.

#### Q2: What happens if Firstock WebSocket disconnects or fails?
- The backend features automatic exponential backoff reconnection and a 30-second heartbeat monitor.
- Additionally, the background **APScheduler + Yahoo Finance rotating price updater runs concurrently as a fallback**, ensuring price data stays updated even if the broker feed is temporarily unreachable.

#### Q3: Why are email alerts not arriving via Gmail?
- Cloud environments (such as Render) block standard outbound SMTP ports (`587`, `465`). BearBells uses the **Resend API** (`RESEND_API_KEY`), which communicates over standard HTTPS (Port 443). Ensure `RESEND_API_KEY` is configured in your `.env`.

#### Q4: How does the Telegram bot pair with a user account?
1. Open your Telegram app and search for your bot username.
2. Send `/start`. The bot will respond with a 6-digit verification code.
3. Call `POST /telegram/verify-code?user_id=<USER_ID>&code=<CODE>` (or enter the code in the frontend UI).

#### Q5: Why didn't an alert trigger even though the stock crossed the price target?
- Check if the alert is in its **4-hour cooldown period** by checking `GET /alerts/cooldown-status/{alert_id}`. Once an alert triggers, it suppresses duplicate notifications for 4 hours to avoid inbox flooding.

#### Q6: How do I test alerts with custom price ticks?
- Use the simulation endpoint: `POST /websocket-test/simulate?symbol=NSE:26000&price=2600`. This injects the price into Redis and immediately evaluates any active alerts for that symbol.
