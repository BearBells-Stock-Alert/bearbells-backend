# BearBells Stock Alert System - Backend Documentation

Welcome to the documentation for the **BearBells Stock Alert System** backend. This document provides a comprehensive overview of what the project is about, its high-level architecture, key functionalities, database schema, background jobs, and a complete code mapping to help developers navigate the codebase.

---

## 📖 Project Overview

**BearBells** is a real-time stock alert and portfolio monitoring system designed primarily for Indian equities (NSE/BSE). It allows users to track their stock portfolios, maintain watchlists, analyze investments (with automated risk assessments), receive AI-generated equity research reports, and set custom alerts. 

The system delivers notifications across multiple channels, including **email (via Resend)** and **Telegram**, backed by a smart, non-spam cooldown mechanism.

---

## 🛠️ Architecture & Technology Stack

The backend is built as a high-performance asynchronous API using the following stack:

```mermaid
graph TD
    Client[Web/Mobile Client] <--> API[FastAPI Web Server]
    
    subgraph Core App
        API --> Auth[Google OAuth2 & JWT]
        API --> DB_ORM[SQLAlchemy ORM]
        API --> Cache[Redis Cache]
    end
    
    subgraph Background Jobs
        Scheduler[APScheduler] --> Task1[Price Updater: Stale-First + Rotating]
        Scheduler --> Task2[Alert Checker: 3m Interval]
        Poller[Telegram Poller Thread] <-- Long Polling --> Telegram_API[Telegram Bot API]
    end

    subgraph Data Sources
        Task1 --> YF[yfinance API]
        Task1 -. Fallback .-> NSE[NSE India API]
        API --> Screener[Screener.in Scraper]
    end

    subgraph AI Engine
        API --> Groq[Groq Llama 3.1 LLM]
    end

    subgraph Notification Services
        Dispatcher[Alert Dispatcher] --> Resend[Resend Email API]
        Dispatcher --> Telegram_Bot[Telegram API]
    end

    DB_ORM <--> DB[(MySQL - Aiven Cloud)]
    Cache <--> Redis[(Redis Cache)]
    Task2 --> Dispatcher
```

*   **Framework**: [FastAPI](file:///d:/Personal%20Projects/bearbells-project/backend/app/main.py) for the REST API endpoints and asynchronous lifecycle management.
*   **Database**: MySQL hosted on **Aiven Cloud**, accessed via [SQLAlchemy](file:///d:/Personal%20Projects/bearbells-project/backend/app/database.py) ORM. Migrations are managed via **Alembic**.
*   **Caching**: [Redis](file:///d:/Personal%20Projects/bearbells-project/backend/app/cache.py) handles low-latency stock price caching and metadata caching to avoid rate-limiting.
*   **Data Scrapers & Fetchers**: 
    *   `yfinance` for core prices and metadata.
    *   [NSEService](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/nse_service.py) as a direct JSON-based fallback for live market data.
    *   [ScreenerService](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/screener_service.py) parses HTML from Screener.in to fetch key ratios (ROE, ROCE, Debt/Equity, Shareholding Patterns) without requiring paid API keys.
*   **Background Worker**: `APScheduler` manages periodic jobs directly inside the FastAPI process, keeping the architecture lightweight.
*   **AI Engine**: [GroqAIService](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/groq_service.py) uses `llama-3.1-8b-instant` to generate polished, structured equity research summaries from raw financial ratios.
*   **Notification Delivery**: [ResendEmailService](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/notification_service.py) and a custom Telegram polling service.

---

## 📁 Directory Structure & Code Map

Here is a map of the backend repository:

*   [main.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/main.py): Application entrypoint. Setup CORS, FastAPI endpoints, routes registration, and startup/shutdown lifecycle logic.
*   [models.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/models.py): SQLAlchemy models describing database schemas.
*   [schemas.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/schemas.py): Pydantic validation schemas (Data Transfer Objects) for APIs.
*   [config.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/config.py): Environment settings, Redis caching variables, batch tuning, and market hours.
*   [auth.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/auth.py): JWT token encoding, verification, and dependency security wrappers.
*   [database.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/database.py): MySQL connection pool and `get_db` session manager.
*   [cache.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/cache.py): Async Redis client utilities for prices and metadata.
*   [routes_users.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/routes_users.py): Google Sign-in flow endpoints.
*   **[routers/](file:///d:/Personal%20Projects/bearbells-project/backend/app/routers/)**:
    *   [alert_router.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/routers/alert_router.py): Alert management, history, and test notification endpoints.
    *   [portfolio_router.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/routers/portfolio_router.py): CRUD for stock portfolio investments, risk analyses, and toggleable auto-alerts.
    *   [report_router.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/routers/report_router.py): Endpoint to trigger the AI-generated stock valuation reports.
    *   [stock_router.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/routers/stock_router.py): Search, list, and single-stock lookups combining MySQL and Redis caches.
    *   [telegram_router.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/routers/telegram_router.py): Web verification verification-code flows for Telegram linking.
    *   [watchlist_router.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/routers/watchlist_router.py): Add, query, and remove stocks in a user's watchlist.
*   **[crud/](file:///d:/Personal%20Projects/bearbells-project/backend/app/crud/)**:
    *   [portfolio.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/crud/portfolio.py): Logic for managing portfolio additions, profit/loss arithmetic, and risk scoring.
    *   [stocks.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/crud/stocks.py): Database lookup functions and high-performance bulk updating mappings.
    *   [watchlist.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/crud/watchlist.py): Operations to link/unlink stocks to a user watchlist.
*   **[services/](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/)**:
    *   [auto_alert_service.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/auto_alert_service.py): Automated stop-loss rule triggers (e.g. creating/updating a stop loss equal to the purchase cost).
    *   [groq_service.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/groq_service.py): Integration with Groq Llama 3.1 LLM for equity notes formatting.
    *   [notification_service.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/notification_service.py): Alert dispatcher handling SMTP/Resend emails, Telegram notifications, and rate-limiting rules.
    *   [nse_service.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/nse_service.py): Direct API connector to nseindia.com for backup quotes.
    *   [price_fetcher.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/price_fetcher.py): Basic web-request price source interface.
    *   [robust_price_fetcher.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/robust_price_fetcher.py): A unified class wrapping YahooFinance sources.
    *   [yahoo_finance_source.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/yahoo_finance_source.py): Async HTTP chart consumer pulling regularMarketPrice, 52-week ranges, and long names.
    *   [screener_service.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/screener_service.py): HTML parser for screener.in ratios.
    *   [stock_data_service.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/stock_data_service.py): Wrapper class consolidating Yahoo, NSE, and Screener data.
    *   [telegram_polling_service.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/telegram_polling_service.py): Long-polling worker class handling bot commands like `/start` (generating a 6-digit link code) and `/help`.
*   **[tasks/](file:///d:/Personal%20Projects/bearbells-project/backend/app/tasks/)**:
    *   [price_updater.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/tasks/price_updater.py): Background process implementing the **Stale-First + Rotating Backup** scheduler.
    *   [alert_checker.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/tasks/alert_checker.py): Periodic task processing enabled alerts against fresh cache prices.
*   **Seeding & Utilities**:
    *   [import_stocks.py](file:///d:/Personal%20Projects/bearbells-project/backend/import_stocks.py): Utility to import a JSON array of stocks into the web API.
    *   [direct_db_import_fixed.py](file:///d:/Personal%20Projects/bearbells-project/backend/direct_db_import_fixed.py): Seeder that directly executes batch MySQL inserts into the remote cloud database.

---

## ⚡ Key Functionalities

### 1. User Authentication & Flow
The application implements Google OAuth2:
1. User logs in on the frontend, redirecting them to a Google Authorization URL.
2. The user is redirected back to [routes_users.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/routes_users.py) with an authorization code.
3. The server exchanges the code for a profile token, reads the email and name, upserts the user in the database, generates a local JWT Access Token, and redirects to the client application.
4. Subsequent requests include a standard JWT Bearer Authorization header validated by [auth.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/auth.py).

### 2. Intelligent Portfolio Analysis
A user can add stock purchases (price, quantity, note) to their portfolio. 
*   **Automated Calculations**: Calculates total invested, current market value, and absolute profit/loss by looking up current cached stock prices.
*   **Risk Level Assessment**: The system computes a rating (`NONE`, `LOW`, `MEDIUM`, `HIGH`) based on overall profit/loss percentage and the count of items currently in loss:
    *   **High Risk**: Overall P&L is < -10% or more than 3 individual holdings are in loss.
    *   **Medium Risk**: Overall P&L is < -5% or more than 1 holding is in loss.
    *   **Low Risk**: Overall P&L is < 0%.
    *   **No Risk**: Overall P&L is positive.

### 3. Comprehensive Alert Engine
Supported alert conditions check stock price movements dynamically.

| Alert Type | Code Type | Trigger Rule | Use Case |
| :--- | :--- | :--- | :--- |
| **Target Price** | `target` | Price $\ge$ threshold | Take-profit alerts |
| **Stop Loss** | `stop_loss` | Price $\le$ threshold | Manual risk cut-offs |
| **Auto Stop Loss** | `stop_loss_auto` | Price $\le$ buying cost | Created automatically on portfolio purchases |
| **52-Week High** | `52w_high` | Price $\ge$ 52w High | Momentum/Breakout alerts |
| **52-Week Low** | `52w_low` | Price $\le$ 52w Low | Value hunting alerts |

#### ⏸️ Anti-Spam Cooldown Logic
To prevent spamming users when a stock price hovers around a threshold, the system enforces a **4-hour cooldown** via `should_trigger_alert_with_cooldown` in [notification_service.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/notification_service.py):
*   Once triggered, a timestamp is set on `last_triggered_at` in the database.
*   The alert will not trigger again unless **4 hours have elapsed**, or the stock price has fluctuated back outside the threshold range and re-entered.

### 4. Background Schedulers
The FastAPI application kicks off background processes managed by `BackgroundScheduler` in [price_updater.py](file:///d:/Personal%20Projects/bearbells-project/backend/app/tasks/price_updater.py):

*   **Price Updater Job (Every 10 minutes)**:
    1.  **Stale-First Strategy**: Fetches up to 40 stocks that have never been updated, or whose data is older than 2 hours.
    2.  **Rotating Backup Strategy**: If fewer than 25 stale stocks exist, it fills a batch of 50 by pulling from a rotating cursor in the database, saving the index pointer to `price_update_state.json`. This ensures *all* stocks in the database are updated sequentially over time.
    3.  Fetches prices asynchronously via [RobustPriceFetcher](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/robust_price_fetcher.py), updates the database using SQLAlchemy batch-mappings (`bulk_update_mappings`), and invalidates the Redis price cache.
*   **Alert Checker Job (Every 3 minutes)**:
    1.  Queries all enabled alerts from the database.
    2.  Compares their thresholds against cached prices in Redis (or falls back to database metrics).
    3.  Dispatches emails or Telegram alerts if criteria are met and the cooldown has expired.

### 5. Telegram Integration Flow
Linking a user's account to a Telegram bot operates via a dual-handshake code verification system:

```
[User Telegram App]               [Telegram Polling Bot]              [Database]                 [BearBells Web UI]
        |                                   |                             |                              |
        |---- Sends /start ---------------->|                             |                              |
        |                                   |---- Generates 6-digit code ->|                              |
        |<--- Replies with Code ------------|                             |                              |
        |                                   |                             |                              |
        |                                   |                             |--- User inputs code in UI -->|
        |                                   |                             |                              |
        |                                   |                             |<-- Calls /verify-code -------|
        |                                   |                             |                              |
        |                                   |                             |--- Marks Code Used ----------|
        |                                   |                             |--- Associates Chat ID -------|
        |<--- Sends Confirmation Message ---|                             |                              |
```

The [TelegramPollingService](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/telegram_polling_service.py) runs on a daemon thread to listen to updates using getUpdates. It includes Render-friendly instance conflict-resolution to prevent multiple staging/prod worker loops from throwing HTTP 409 errors.

### 6. AI Stock Reports Service
Users can generate detailed equity research. [ReportService](file:///d:/Personal%20Projects/bearbells-project/backend/app/services/report_service.py) operates dynamically:
1.  **Consolidates Data**: Pulls stock history from Yahoo Finance and scrapes capital efficiency ratios (ROE/ROCE), debt ratios, and shareholding percentages from Screener.in.
2.  **Deterministic Scoring**: Computes a Quality Score and a Valuation Score (0-100) using transparent, rules-based logic.
3.  **Generates Strategy Metrics**: Suggests Conservative Entry zones ($90\%$ of price), Aggressive Entry zones ($95\%$ of price), and a Stop-Loss recommendation ($85\%$ of price).
4.  **Generates AI Summary**: Pipes a structured financial digest into Groq's Llama 3.1 LLM, which rewrites it into a formal equity research note.
5.  **Caches Result**: Caches structured JSON, raw text, and HTML-styled templates in Redis/SQL.

---

## 🗄️ Database Schema

The database consists of the following tables managed by SQLAlchemy:

```mermaid
erDiagram
    users ||--o{ portfolio_items : has
    users ||--o{ alerts : configures
    users ||--o{ notifications : receives
    users ||--o{ telegram_accounts : links
    users ||--o{ telegram_verifications : requests
    users ||--o{ notification_preferences : set
    users ||--o{ stock_reports : creates
    
    stocks ||--o{ portfolio_items : references
    stocks ||--o{ alerts : monitors
    stocks ||--o{ watchlist : contains
    
    portfolio_items ||--o{ alerts : links_to
    alerts ||--o{ alert_trigger_logs : triggers
    alerts ||--o{ notification_logs : logs

    users {
        int id PK
        string google_id UK
        string email UK
        string name
        datetime created_at
    }

    stocks {
        int id PK
        string symbol UK
        string name
        string exchange
        float last_price
        datetime last_price_at
        float fifty_two_week_high
        float fifty_two_week_low
        float market_cap
        float pe_ratio
        float dividend_yield
        string sector
        datetime created_at
    }

    portfolio_items {
        int id PK
        int user_id FK
        int stock_id FK
        float buying_price
        float quantity
        string note
        boolean enabled
        datetime created_at
        datetime updated_at
        float current_value
        float profit_loss
    }

    alerts {
        int id PK
        int user_id FK
        int stock_id FK
        int portfolio_item_id FK
        string alert_type
        float threshold
        string comparison
        boolean enabled
        datetime last_triggered_at
        datetime created_at
    }

    alert_trigger_logs {
        int id PK
        int alert_id FK
        datetime triggered_at
        float price_at_trigger
    }

    notifications {
        int id PK
        int user_id FK
        string message
        datetime sent_at
        string channel
        string status
    }

    telegram_accounts {
        int id PK
        int user_id FK UK
        string telegram_user_id UK
        string chat_id
        string username
        string first_name
        boolean is_verified
        datetime verified_at
        datetime created_at
        datetime updated_at
    }

    telegram_verifications {
        int id PK
        int user_id FK
        string verification_code UK
        string chat_id
        boolean is_used
        datetime used_at
        datetime expires_at
        datetime created_at
    }

    notification_logs {
        int id PK
        int user_id FK
        int alert_id FK
        string channel
        string recipient
        boolean success
        text error_message
        string subject
        text message_preview
        datetime sent_at
    }

    notification_preferences {
        int id PK
        int user_id FK UK
        boolean email_enabled
        boolean telegram_enabled
        boolean sms_enabled
        boolean push_enabled
        float percent_threshold
        boolean only_important_alerts
        int quiet_hours_start
        int quiet_hours_end
        boolean batch_notifications
        datetime created_at
        datetime updated_at
    }

    watchlist {
        int id PK
        int user_id FK
        int stock_id FK
        datetime created_at
    }

    stock_reports {
        int id PK
        int user_id FK
        int stock_id FK
        text report_text
        text data_json
        datetime created_at
    }
```

---

## 🛠️ Configuration & Setup

### Environment Variables (.env)
A typical `.env` configuration file requires:

```ini
# Application environment
ENVIRONMENT=development
SECRET_KEY=your_jwt_secret_key_here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440

# Database
DATABASE_URL=mysql+pymysql://user:password@host:port/database

# Redis Caching
REDIS_URL=redis://localhost:6379/0

# Authentication
GOOGLE_CLIENT_ID=google_oauth_client_id
GOOGLE_CLIENT_SECRET=google_oauth_client_secret
GOOGLE_REDIRECT_URI=http://localhost:8000/api/users/google-auth
FRONTEND_URL=http://localhost:3000

# Resend Email Integration
RESEND_API_KEY=re_your_api_key
RESEND_SENDER_EMAIL=BearBells <alerts@yourdomain.com>

# Telegram Integration
TELEGRAM_BOT_TOKEN=your_bot_father_token

# AI Summarization
GROQ_API_KEY=gsk_your_groq_token
```

### Seeding Data
1.  Ensure tables are generated by running alembic migrations (`alembic upgrade head`) or by accessing the `/create-tables` endpoint.
2.  Use the CLI seeder scripts:
    *   First export stocks from another database or JSON structure to create `stocks_export.json`.
    *   Execute [direct_db_import_fixed.py](file:///d:/Personal%20Projects/bearbells-project/backend/direct_db_import_fixed.py) to write symbols and names straight to the MySQL connection, bypassing web layers.
    *   Alternatively, execute [import_stocks.py](file:///d:/Personal%20Projects/bearbells-project/backend/import_stocks.py) to test seeding through endpoint routes.
