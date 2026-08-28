# app/main.py
import os
from fastapi import FastAPI, Depends, BackgroundTasks, Query
from app.database import engine
from app import models
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text
from contextlib import asynccontextmanager
import logging
import asyncio
from app.config import settings

# Configure logging FIRST
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
    ]
)
logger = logging.getLogger("main")

# Global variables
telegram_poller = None
firstock_ws_manager = None  # WebSocket manager for Firstock

# Only create tables in development
if os.getenv("ENVIRONMENT") != "production":
    models.Base.metadata.create_all(bind=engine)
    logging.info("✅ Development database tables created")

from app.crud.stocks import get_all_symbols
from app.routers import portfolio_router, report_router, stock_router, alert_router, telegram_router, watchlist_router
from app.routers import websocket_test_router  # Import the new test router
from app.tasks.price_updater import start_scheduler, stop_scheduler, update_prices_sync
from app.cache import init_redis, close_redis
from app import database
from app.routes_users import router as user_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup ---
    logger.info("🚀 STARTING BEARBELLS APPLICATION...")
    
    global telegram_poller, firstock_ws_manager
    
    # Initialize Redis
    try:
        await init_redis()
        logger.info("✅ Redis initialized")
    except Exception as e:
        logger.error(f"❌ Redis init failed: {e}")
    
    # ✅ Initialize Firstock WebSocket using SDK
    try:
        # Check if SDK is available and credentials exist
        from app.services.firstock_sdk_service import FirstockSDKManager, SDK_AVAILABLE
        from app.routers.websocket_test_router import set_websocket_manager
        
        if SDK_AVAILABLE and settings.firstock_user_id:
            logger.info("🔌 Initializing Firstock SDK WebSocket...")
            
            firstock_ws_manager = FirstockSDKManager()
            success = await firstock_ws_manager.initialize()
            
            if success:
                logger.info("✅ Firstock SDK WebSocket initialized")
                
                # Set the WebSocket manager in the test router
                set_websocket_manager(firstock_ws_manager)
                logger.info("✅ WebSocket manager registered with test router")
                
                # Subscribe to all stocks in database
                try:
                    db = next(database.get_db())
                    all_symbols = get_all_symbols(db)
                    
                    if all_symbols:
                        # Subscribe in batches of 50 to avoid rate limits
                        batch_size = 50
                        total_batches = (len(all_symbols) + batch_size - 1) // batch_size
                        
                        for i in range(0, len(all_symbols), batch_size):
                            batch = all_symbols[i:i+batch_size]
                            await firstock_ws_manager.subscribe(batch)
                            logger.info(f"✅ Subscribed to {len(batch)} stocks (batch {i//batch_size + 1}/{total_batches})")
                            await asyncio.sleep(0.5)  # Avoid rate limiting
                        
                        db.close()
                        logger.info(f"✅ Subscribed to all {len(all_symbols)} stocks via WebSocket")
                    else:
                        logger.warning("⚠️ No stocks found in database to subscribe")
                        db.close()
                    
                except Exception as e:
                    logger.error(f"❌ Failed to subscribe stocks: {e}")
            else:
                logger.warning("⚠️ Firstock SDK initialization failed")
        else:
            if not SDK_AVAILABLE:
                logger.warning("⚠️ Firstock SDK not available. Install with: pip install thefirstock")
            if not settings.firstock_user_id:
                logger.warning("⚠️ FIRSTOCK_USER_ID not set in .env")
                
    except ImportError as e:
        logger.error(f"❌ Firstock SDK import error: {e}")
        logger.info("💡 Install with: pip install thefirstock")
    except Exception as e:
        logger.error(f"❌ Firstock WebSocket initialization failed: {e}")
    
    # Start price updater scheduler (as fallback)
    try:
        start_scheduler()
        logger.info("✅ Price updater scheduler started (fallback)")
    except Exception as e:
        logger.error(f"❌ Scheduler start failed: {e}")
    
    # Start Telegram polling
    try:
        if settings.telegram_bot_token:
            from app.services.telegram_polling_service import TelegramPollingService
            telegram_poller = TelegramPollingService(settings.telegram_bot_token)
            telegram_poller.start()
            logger.info("✅ Telegram polling started")
        else:
            logger.warning("🔕 Telegram bot token not set - polling disabled")
    except Exception as e:
        logger.error(f"❌ Telegram polling start failed: {e}")
    
    yield

    # --- Shutdown ---
    logger.info("🛑 SHUTTING DOWN BEARBELLS APPLICATION...")
    
    # Stop Firstock WebSocket
    if firstock_ws_manager:
        try:
            await firstock_ws_manager.disconnect()
            logger.info("✅ Firstock WebSocket stopped")
        except Exception as e:
            logger.error(f"❌ Error stopping WebSocket: {e}")
    
    # Stop Telegram polling
    if telegram_poller:
        telegram_poller.stop()
        logger.info("✅ Telegram polling stopped")
    
    # Stop scheduler
    try:
        stop_scheduler()
        logger.info("✅ Price updater scheduler stopped")
    except Exception as e:
        logger.error(f"❌ Scheduler stop failed: {e}")
    
    # Close Redis
    try:
        await close_redis()
        logger.info("✅ Redis connection closed")
    except Exception as e:
        logger.error(f"❌ Redis close failed: {e}")


app = FastAPI(
    title="BearBells Stock Alert System",
    lifespan=lifespan,
    debug=True
)

# Configure CORS
origins = [
    "http://localhost:3000",
    "http://localhost:8000",
    "https://bearbells-frontend.vercel.app",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(user_router)
app.include_router(stock_router.router)
app.include_router(portfolio_router.router)
app.include_router(alert_router.router)
app.include_router(telegram_router.router)
app.include_router(watchlist_router.router)
app.include_router(report_router.router)
app.include_router(websocket_test_router.router)  # ✅ Add the WebSocket test router


# ============================================================================
# HEALTH & STATUS ENDPOINTS
# ============================================================================

@app.get("/")
def root():
    logger.info("🌐 Root endpoint accessed")
    return {"message": "Welcome to BearBells API 🚀"}


@app.get("/test-db")
def test_db_connection(db: Session = Depends(database.get_db)):
    try:
        db.execute(text("SELECT 1")) 
        logger.info("✅ Database connection test passed")
        return {"status": "Database connected successfully!"}
    except Exception as e:
        logger.error(f"❌ Database connection test failed: {e}")
        return {"status": "Database connection failed", "error": str(e)}


# ============================================================================
# PRICE UPDATE ENDPOINTS (Fallback - WebSocket is primary now)
# ============================================================================

@app.post("/trigger-price-update")
def trigger_price_update(background_tasks: BackgroundTasks):
    """Manual endpoint to trigger price updates - using background tasks"""
    logger.info("🎯 Manual price update triggered via API")
    
    # Use background task to avoid blocking
    background_tasks.add_task(trigger_price_update_task)
    return {"status": "Price update started in background"}


def trigger_price_update_task():
    """Background task to trigger price update"""
    try:
        from app.tasks.price_updater import update_prices_sync
        update_prices_sync()
    except Exception as e:
        logger.error(f"❌ Background price update failed: {e}")


@app.post("/test-fetcher")
def test_fetcher():
    """Test the robust fetcher directly"""
    logger.info("🧪 Testing robust fetcher via API")
    try:
        from app.tasks.price_updater import test_yahoo_finance
        test_yahoo_finance()
        return {"status": "Fetcher test completed"}
    except Exception as e:
        logger.error(f"❌ Fetcher test failed: {e}")
        return {"status": "Fetcher test failed", "error": str(e)}


# ============================================================================
# ALERT MANAGEMENT ENDPOINTS
# ============================================================================

@app.get("/alert-status")
def get_alert_status():
    """Get current status of the alert checking system"""
    from app.tasks.alert_checker import get_alert_check_status
    return get_alert_check_status()


@app.post("/test-alert-check")
def test_alert_check():
    """Manually trigger alert checking (for testing)"""
    logger.info("🧪 Manual alert check triggered via API")
    
    from app.tasks.alert_checker import check_alerts_sync
    stats = check_alerts_sync()
    
    return {
        "status": "success",
        "stats": stats,
        "message": f"Checked {stats['checked']} alerts, triggered {stats['triggered']}"
    }


# ============================================================================
# NOTIFICATION ENDPOINTS
# ============================================================================

@app.post("/test-resend-email")
def test_resend_email(
    email: str = Query(..., description="Email to test"),
    db: Session = Depends(database.get_db)
):
    """Test Resend email sending"""
    from app.services.notification_service import ResendEmailService
    
    email_service = ResendEmailService()
    test_body = """
    <h2>🧪 Test Email from BearBells</h2>
    <p>If you're receiving this, your Resend email alerts are working perfectly!</p>
    <p><strong>Environment:</strong> Production</p>
    """
    
    success = email_service.send_alert_email(email, "🧪 BearBells Resend Test", test_body)
    
    return {
        "success": success,
        "email": email,
        "message": "Test email sent successfully" if success else "Failed to send test email",
        "provider": "Resend"
    }


# ============================================================================
# SYSTEM STATUS & DIAGNOSTIC ENDPOINTS
# ============================================================================

@app.get("/scheduler-status")
def scheduler_status():
    from app.tasks.price_updater import _scheduler
    if _scheduler and _scheduler.running:
        jobs = _scheduler.get_jobs()
        logger.info(f"📊 Scheduler status: running with {len(jobs)} jobs")
        return {
            "status": "running", 
            "jobs": len(jobs),
            "next_run": str(jobs[0].next_run_time) if jobs else "No jobs"
        }
    logger.warning("📊 Scheduler status: stopped")
    return {"status": "stopped"}


@app.post("/create-tables")
def create_tables():
    """One-time endpoint to create database tables in production"""
    try:
        models.Base.metadata.create_all(bind=engine)
        logger.info("✅ Database tables created successfully")
        return {"status": "success", "message": "Database tables created"}
    except Exception as e:
        logger.error(f"❌ Table creation failed: {e}")
        return {"status": "error", "message": str(e)}


@app.get("/update-status")
def get_update_status():
    """Get current status of the price update system"""
    from app.tasks.price_updater import get_update_status
    return get_update_status()


@app.post("/manual-update")
def manual_update():
    """Manually trigger a price update"""
    logger.info("🎯 Manual price update triggered via API")
    
    import threading
    def run_update():
        from app.tasks.price_updater import update_prices_sync
        update_prices_sync()
    
    thread = threading.Thread(target=run_update)
    thread.daemon = True
    thread.start()
    
    return {
        "status": "Price update started in background",
        "message": "Check logs for progress"
    }


# ============================================================================
# TELEGRAM DEBUG ENDPOINTS
# ============================================================================

@app.get("/debug-telegram-polling")
def debug_telegram_polling():
    """Check if Telegram polling service is running"""
    global telegram_poller
    
    status = {
        "environment": os.getenv("ENVIRONMENT"),
        "bot_token_exists": bool(settings.telegram_bot_token),
        "polling_service_exists": telegram_poller is not None,
        "polling_service_running": telegram_poller.running if telegram_poller else False,
        "polling_thread_alive": telegram_poller.thread.is_alive() if telegram_poller and hasattr(telegram_poller, 'thread') and telegram_poller.thread else False
    }
    
    return status


@app.post("/start-telegram-polling")
def start_telegram_polling():
    """Manually start Telegram polling service"""
    global telegram_poller
    
    try:
        if telegram_poller and telegram_poller.running:
            return {"status": "already_running", "message": "Telegram polling is already running"}
        
        from app.services.telegram_polling_service import TelegramPollingService
        telegram_poller = TelegramPollingService(settings.telegram_bot_token)
        telegram_poller.start()
        
        return {
            "status": "success",
            "message": "Telegram polling started manually",
            "running": telegram_poller.running
        }
    except Exception as e:
        logger.error(f"Failed to start Telegram polling: {e}")
        return {"status": "error", "message": str(e)}


# ============================================================================
# WEBSOCKET DEBUG ENDPOINTS (Direct, without the test router)
# ============================================================================

@app.get("/debug-websocket")
def debug_websocket():
    """Check if Firstock WebSocket is running"""
    global firstock_ws_manager
    
    if not firstock_ws_manager:
        return {
            "status": "error",
            "message": "WebSocket manager not initialized",
            "details": {
                "manager_exists": False,
                "is_connected": False,
                "subscribed_count": 0
            }
        }
    
    return {
        "status": "success" if firstock_ws_manager.is_connected() else "warning",
        "message": "WebSocket is connected" if firstock_ws_manager.is_connected() else "WebSocket is disconnected",
        "details": {
            "manager_exists": True,
            "is_connected": firstock_ws_manager.is_connected(),
            "subscribed_count": len(firstock_ws_manager.get_subscribed_tokens()),
            "subscribed_preview": list(firstock_ws_manager.get_subscribed_tokens())[:10]
        }
    }


@app.get("/debug-credentials")
def debug_credentials():
    """Check if Firstock credentials are loaded"""
    return {
        "firstock_user_id": bool(settings.firstock_user_id),
        "firstock_api_key": bool(settings.firstock_api_key),
        "firstock_vendor_code": bool(settings.firstock_vendor_code),
        "firstock_totp_secret": bool(settings.firstock_totp_secret),
        "all_present": all([
            settings.firstock_user_id,
            settings.firstock_api_key,
            settings.firstock_vendor_code
        ])
    }


@app.post("/websocket/subscribe")
async def websocket_subscribe(
    symbols: str = Query(..., description="Comma-separated symbols to subscribe to")
):
    """Manually subscribe to symbols via WebSocket"""
    global firstock_ws_manager
    
    if not firstock_ws_manager:
        return {"status": "error", "message": "WebSocket not initialized"}
    
    try:
        symbol_list = [s.strip() for s in symbols.split(",")]
        await firstock_ws_manager.subscribe(symbol_list)
        return {
            "status": "success",
            "subscribed": symbol_list,
            "total_subscribed": len(firstock_ws_manager.get_subscribed_tokens())
        }
    except Exception as e:
        logger.error(f"❌ WebSocket subscription failed: {e}")
        return {"status": "error", "message": str(e)}


@app.post("/websocket/unsubscribe")
async def websocket_unsubscribe(
    symbols: str = Query(..., description="Comma-separated symbols to unsubscribe from")
):
    """Manually unsubscribe from symbols via WebSocket"""
    global firstock_ws_manager
    
    if not firstock_ws_manager:
        return {"status": "error", "message": "WebSocket not initialized"}
    
    try:
        symbol_list = [s.strip() for s in symbols.split(",")]
        await firstock_ws_manager.unsubscribe(symbol_list)
        return {
            "status": "success",
            "unsubscribed": symbol_list,
            "total_subscribed": len(firstock_ws_manager.get_subscribed_tokens())
        }
    except Exception as e:
        logger.error(f"❌ WebSocket unsubscription failed: {e}")
        return {"status": "error", "message": str(e)}


@app.get("/rotation-info")
def get_rotation_info():
    """Get detailed information about the rotating batch system"""
    from app.tasks.price_updater import load_update_state
    from app.database import get_db
    
    db = next(get_db())
    try:
        state = load_update_state()
        all_symbols = get_all_symbols(db)
        total_stocks = len(all_symbols)
        
        last_index = state.get("last_index", 0)
        batch_size = 50
        end_index = last_index + batch_size
        
        if end_index >= total_stocks:
            next_batch = all_symbols[last_index:] + all_symbols[:end_index - total_stocks]
        else:
            next_batch = all_symbols[last_index:end_index]
        
        return {
            "rotation_state": state,
            "total_stocks": total_stocks,
            "next_batch_preview": next_batch[:10],
            "next_batch_size": len(next_batch),
            "system": "Stale-First + Rotating Backup"
        }
    finally:
        db.close()


if __name__ == "__main__":
    import uvicorn
    logger.info("🎯 Starting server directly...")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")