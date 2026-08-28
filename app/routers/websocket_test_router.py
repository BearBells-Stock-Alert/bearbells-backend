# app/routers/websocket_test_router.py
"""
WebSocket Test Router - Endpoints for testing Firstock WebSocket integration
"""

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
import logging
import redis.asyncio as redis
from datetime import datetime
import asyncio

from app import database, models
from app.config import settings

logger = logging.getLogger("websocket_test_router")
router = APIRouter(prefix="/websocket-test", tags=["WebSocket Testing"])

# Global reference to WebSocket manager (will be set from main.py)
_websocket_manager = None


def set_websocket_manager(manager):
    """Set the WebSocket manager instance for testing endpoints"""
    global _websocket_manager
    _websocket_manager = manager
    logger.info("✅ WebSocket manager set in websocket_test_router")


# ============================================================================
# WEBSOCKET CONNECTION STATUS ENDPOINTS
# ============================================================================

@router.get("/status")
def get_websocket_status():
    """
    🧪 Get WebSocket connection status
    
    Returns detailed status of the WebSocket connection.
    """
    global _websocket_manager
    
    if not _websocket_manager:
        return {
            "status": "error",
            "message": "WebSocket manager not initialized",
            "details": {
                "manager_exists": False,
                "is_connected": False,
                "subscribed_count": 0,
                "sdk_available": False
            }
        }
    
    try:
        subscribed = _websocket_manager.get_subscribed_tokens()
        return {
            "status": "success" if _websocket_manager.is_connected() else "warning",
            "message": "WebSocket is connected" if _websocket_manager.is_connected() else "WebSocket is disconnected",
            "details": {
                "manager_exists": True,
                "is_connected": _websocket_manager.is_connected(),
                "subscribed_count": len(subscribed),
                "subscribed_preview": list(subscribed)[:10],
                "sdk_version": "4.1.0"
            }
        }
    except Exception as e:
        logger.error(f"Error getting status: {e}")
        return {
            "status": "error",
            "message": f"Error checking status: {str(e)}",
            "details": {
                "manager_exists": True,
                "is_connected": False
            }
        }


# ============================================================================
# WEBSOCKET CONNECTION MANAGEMENT ENDPOINTS
# ============================================================================

@router.post("/connect")
async def connect_websocket(
    background_tasks: BackgroundTasks,
    db: Session = Depends(database.get_db)
):
    """
    🔌 Manually connect to Firstock WebSocket
    
    This endpoint attempts to establish a WebSocket connection to Firstock.
    Useful if the automatic connection failed during startup.
    """
    global _websocket_manager
    
    if _websocket_manager and _websocket_manager.is_connected():
        return {
            "status": "warning",
            "message": "WebSocket is already connected",
            "connected": True
        }
    
    try:
        from app.services.firstock_sdk_service import FirstockSDKManager, SDK_AVAILABLE
        
        if not SDK_AVAILABLE:
            return {
                "status": "error",
                "message": "Firstock SDK not available. Install with: pip install thefirstock"
            }
        
        if not settings.firstock_user_id:
            return {
                "status": "error",
                "message": "FIRSTOCK_USER_ID not set in .env"
            }
        
        # Initialize WebSocket
        _websocket_manager = FirstockSDKManager()
        success = await _websocket_manager.initialize()
        
        if not success:
            return {
                "status": "error",
                "message": "Failed to initialize WebSocket connection"
            }
        
        # Subscribe to stocks in background
        background_tasks.add_task(subscribe_all_stocks_background, db)
        
        return {
            "status": "success",
            "message": "WebSocket connection initiated",
            "connected": _websocket_manager.is_connected()
        }
        
    except Exception as e:
        logger.error(f"❌ Connection failed: {e}")
        return {
            "status": "error",
            "message": f"Connection failed: {str(e)}"
        }


@router.post("/disconnect")
async def disconnect_websocket():
    """
    🔌 Disconnect from Firstock WebSocket
    """
    global _websocket_manager
    
    if not _websocket_manager:
        return {
            "status": "warning",
            "message": "WebSocket manager not initialized"
        }
    
    try:
        await _websocket_manager.disconnect()
        return {
            "status": "success",
            "message": "WebSocket disconnected"
        }
    except Exception as e:
        logger.error(f"❌ Disconnect failed: {e}")
        return {
            "status": "error",
            "message": f"Disconnect failed: {str(e)}"
        }


# ============================================================================
# WEBSOCKET SUBSCRIPTION MANAGEMENT ENDPOINTS
# ============================================================================

@router.post("/subscribe")
async def subscribe_to_symbols(
    symbols: str = Query(..., description="Comma-separated symbols (e.g., NSE:26000,NSE:2885)"),
    db: Session = Depends(database.get_db)
):
    """
    🧪 Subscribe to symbols via WebSocket
    
    This endpoint subscribes to the specified symbols through the Firstock WebSocket.
    
    Example:
    POST /websocket-test/subscribe?symbols=NSE:26000,NSE:2885
    """
    global _websocket_manager
    
    try:
        if not _websocket_manager:
            return {
                "status": "error",
                "message": "WebSocket manager not initialized. Please connect first.",
                "websocket_connected": False
            }
        
        if not _websocket_manager.is_connected():
            return {
                "status": "error",
                "message": "WebSocket is not connected. Please connect first.",
                "websocket_connected": False
            }
        
        # Parse symbols
        symbol_list = [s.strip() for s in symbols.split(",") if s.strip()]
        
        if not symbol_list:
            return {
                "status": "error",
                "message": "No valid symbols provided"
            }
        
        # Subscribe
        success = await _websocket_manager.subscribe(symbol_list)
        
        if not success:
            return {
                "status": "error",
                "message": "Subscription failed. Check logs for details.",
                "symbols_requested": symbol_list
            }
        
        # Get current subscribed tokens
        subscribed = _websocket_manager.get_subscribed_tokens()
        
        # Check Redis for price data
        price_data = await _get_price_data_from_redis(symbol_list)
        
        return {
            "status": "success",
            "action": "subscribe",
            "message": f"Subscribed to {len(symbol_list)} symbols",
            "symbols_requested": symbol_list,
            "websocket_connected": True,
            "total_subscribed_tokens": len(subscribed),
            "subscribed_tokens_preview": list(subscribed)[:20],
            "price_data_in_redis": price_data,
            "tip": "Use GET /websocket-test/data?symbol=NSE:26000 to check individual symbol data"
        }
        
    except Exception as e:
        logger.error(f"❌ WebSocket subscription failed: {e}")
        return {
            "status": "error",
            "message": f"WebSocket subscription failed: {str(e)}",
            "websocket_connected": _websocket_manager.is_connected() if _websocket_manager else False
        }


@router.post("/unsubscribe")
async def unsubscribe_from_symbols(
    symbols: str = Query(..., description="Comma-separated symbols (e.g., NSE:26000,NSE:2885)"),
    db: Session = Depends(database.get_db)
):
    """
    🧪 Unsubscribe from symbols via WebSocket
    
    This endpoint unsubscribes from the specified symbols through the Firstock WebSocket.
    
    Example:
    POST /websocket-test/unsubscribe?symbols=NSE:26000,NSE:2885
    """
    global _websocket_manager
    
    try:
        if not _websocket_manager:
            return {
                "status": "error",
                "message": "WebSocket manager not initialized",
                "websocket_connected": False
            }
        
        if not _websocket_manager.is_connected():
            return {
                "status": "error",
                "message": "WebSocket is not connected",
                "websocket_connected": False
            }
        
        # Parse symbols
        symbol_list = [s.strip() for s in symbols.split(",") if s.strip()]
        
        if not symbol_list:
            return {
                "status": "error",
                "message": "No valid symbols provided"
            }
        
        # Unsubscribe
        success = await _websocket_manager.unsubscribe(symbol_list)
        
        if not success:
            return {
                "status": "error",
                "message": "Unsubscription failed. Check logs for details.",
                "symbols_requested": symbol_list
            }
        
        # Get current subscribed tokens
        subscribed = _websocket_manager.get_subscribed_tokens()
        
        return {
            "status": "success",
            "action": "unsubscribe",
            "message": f"Unsubscribed from {len(symbol_list)} symbols",
            "symbols_requested": symbol_list,
            "websocket_connected": True,
            "total_subscribed_tokens": len(subscribed),
            "subscribed_tokens_preview": list(subscribed)[:20]
        }
        
    except Exception as e:
        logger.error(f"❌ WebSocket unsubscription failed: {e}")
        return {
            "status": "error",
            "message": f"WebSocket unsubscription failed: {str(e)}",
            "websocket_connected": _websocket_manager.is_connected() if _websocket_manager else False
        }


@router.post("/subscribe-all")
async def subscribe_to_all_stocks(
    db: Session = Depends(database.get_db)
):
    """
    🧪 Subscribe to ALL stocks in the database
    
    This endpoint subscribes to all stocks in your database through the WebSocket.
    Useful for initial setup or re-subscription.
    
    Example:
    POST /websocket-test/subscribe-all
    
    This will subscribe to all stocks in batches of 50.
    """
    global _websocket_manager
    
    try:
        if not _websocket_manager:
            return {
                "status": "error",
                "message": "WebSocket manager not initialized",
                "websocket_connected": False
            }
        
        if not _websocket_manager.is_connected():
            return {
                "status": "error",
                "message": "WebSocket is not connected",
                "websocket_connected": False
            }
        
        # Get all stocks from database
        from app.crud.stocks import get_all_symbols
        all_symbols = get_all_symbols(db)
        
        if not all_symbols:
            return {
                "status": "warning",
                "message": "No stocks found in database",
                "websocket_connected": True
            }
        
        # Subscribe in batches of 50
        batch_size = 50
        total_batches = (len(all_symbols) + batch_size - 1) // batch_size
        subscribed_count = 0
        failed_symbols = []
        
        for i in range(0, len(all_symbols), batch_size):
            batch = all_symbols[i:i+batch_size]
            success = await _websocket_manager.subscribe(batch)
            if success:
                subscribed_count += len(batch)
                logger.info(f"✅ Subscribed to {len(batch)} stocks (batch {i//batch_size + 1}/{total_batches})")
            else:
                failed_symbols.extend(batch)
                logger.error(f"❌ Failed to subscribe batch {i//batch_size + 1}")
            
            await asyncio.sleep(0.5)  # Avoid rate limiting
        
        # Get current subscribed tokens
        subscribed = _websocket_manager.get_subscribed_tokens()
        
        return {
            "status": "success" if not failed_symbols else "partial",
            "action": "subscribe_all",
            "message": f"Subscribed to {subscribed_count} stocks across {total_batches} batches",
            "websocket_connected": True,
            "total_subscribed_tokens": len(subscribed),
            "total_stocks_in_db": len(all_symbols),
            "failed_subscriptions": failed_symbols if failed_symbols else None
        }
        
    except Exception as e:
        logger.error(f"❌ Subscribe all failed: {e}")
        return {
            "status": "error",
            "message": f"Subscribe all failed: {str(e)}",
            "websocket_connected": _websocket_manager.is_connected() if _websocket_manager else False
        }


# ============================================================================
# WEBSOCKET DATA RETRIEVAL ENDPOINTS
# ============================================================================

@router.get("/data")
async def get_symbol_data(
    symbol: str = Query(..., description="Symbol to check (e.g., NSE:26000 or 26000)"),
    db: Session = Depends(database.get_db)
):
    """
    🧪 Check if WebSocket data is being received for a symbol
    
    This endpoint checks if we're receiving WebSocket data for a specific symbol
    and stores it in Redis.
    
    Example:
    GET /websocket-test/data?symbol=NSE:26000
    """
    try:
        # Clean symbol
        clean_symbol = symbol.split(":")[-1] if ":" in symbol else symbol
        
        # Get data from Redis
        price_data = await _get_price_data_from_redis([clean_symbol])
        
        if clean_symbol not in price_data or price_data[clean_symbol] is None:
            return {
                "status": "warning",
                "symbol": clean_symbol,
                "message": "No data found in Redis for this symbol",
                "suggestion": "Subscribe to this symbol first using POST /websocket-test/subscribe?symbols=NSE:26000"
            }
        
        # Check if data is fresh (within last 30 seconds)
        redis_client = redis.from_url(settings.redis_url, decode_responses=True)
        timestamp = await redis_client.hget("stocks:prices_ts", clean_symbol)
        await redis_client.close()
        
        current_time = datetime.now().timestamp()
        is_fresh = False
        if timestamp:
            try:
                feed_time = float(timestamp)
                time_diff = current_time - feed_time
                is_fresh = time_diff < 30
            except:
                pass
        
        # Get metadata
        redis_client = redis.from_url(settings.redis_url, decode_responses=True)
        metadata = await redis_client.hgetall(f"stocks:meta:{clean_symbol}")
        await redis_client.close()
        
        return {
            "status": "success",
            "symbol": clean_symbol,
            "current_price": price_data[clean_symbol],
            "timestamp": timestamp,
            "is_data_fresh": is_fresh,
            "metadata": metadata if metadata else {},
            "message": "✅ Data is being received via WebSocket!" if is_fresh else "⚠️ Data is stale. WebSocket might not be updating this symbol."
        }
        
    except Exception as e:
        logger.error(f"❌ Error checking WebSocket data: {e}")
        return {
            "status": "error",
            "message": f"Error: {str(e)}"
        }


@router.get("/all-data")
async def get_all_symbol_data(
    limit: int = Query(10, description="Number of symbols to return", ge=1, le=100),
    db: Session = Depends(database.get_db)
):
    """
    🧪 Get all symbol data from Redis
    
    Returns all symbol prices stored in Redis, limited to the specified limit.
    
    Example:
    GET /websocket-test/all-data?limit=20
    """
    try:
        redis_client = redis.from_url(settings.redis_url, decode_responses=True)
        
        # Get all prices
        prices = await redis_client.hgetall("stocks:prices")
        await redis_client.close()
        
        if not prices:
            return {
                "status": "warning",
                "message": "No price data found in Redis",
                "suggestion": "Wait for WebSocket to receive data or use POST /websocket-test/subscribe-all"
            }
        
        # Convert to dict and sort by symbol
        price_dict = {k: float(v) for k, v in prices.items()}
        sorted_items = sorted(price_dict.items(), key=lambda x: x[0])[:limit]
        
        return {
            "status": "success",
            "total_symbols": len(prices),
            "showing": len(sorted_items),
            "prices": dict(sorted_items),
            "tip": "Use GET /websocket-test/data?symbol=SYMBOL to check individual symbol details"
        }
        
    except Exception as e:
        logger.error(f"❌ Error getting all data: {e}")
        return {
            "status": "error",
            "message": f"Error: {str(e)}"
        }


# ============================================================================
# WEBSOCKET SIMULATION ENDPOINTS (For Testing Alerts)
# ============================================================================

@router.post("/simulate")
async def simulate_price_update(
    symbol: str = Query(..., description="Symbol to simulate (e.g., NSE:26000)"),
    price: float = Query(..., description="Simulated price in rupees"),
    db: Session = Depends(database.get_db)
):
    """
    🧪 Simulate a WebSocket price update
    
    This manually injects a price update into Redis, simulating a WebSocket message.
    Useful for testing alert triggers without waiting for real market data.
    
    Example:
    POST /websocket-test/simulate?symbol=NSE:26000&price=26000
    """
    try:
        clean_symbol = symbol.split(":")[-1] if ":" in symbol else symbol
        
        # Store in Redis
        redis_client = redis.from_url(settings.redis_url, decode_responses=True)
        
        # Update price
        await redis_client.hset("stocks:prices", clean_symbol, str(price))
        
        # Update timestamp
        timestamp = int(datetime.now().timestamp())
        await redis_client.hset("stocks:prices_ts", clean_symbol, str(timestamp))
        
        # Update metadata
        metadata = {
            "high": str(price * 1.02),
            "low": str(price * 0.98),
            "volume": "1000",
            "last_trade_time": str(timestamp),
            "last_updated": datetime.now().isoformat()
        }
        await redis_client.hset(f"stocks:meta:{clean_symbol}", mapping=metadata)
        await redis_client.expire(f"stocks:meta:{clean_symbol}", 180)
        
        await redis_client.close()
        
        # Check alerts for this symbol (if alert service exists)
        triggered_alerts = []
        try:
            from app.services.auto_alert_service import AlertService
            alert_service = AlertService()
            triggered_alerts = await alert_service.check_alerts_for_symbol(clean_symbol, price)
        except ImportError:
            logger.warning("AlertService not found, skipping alert check")
        
        return {
            "status": "success",
            "message": f"✅ Simulated price update for {clean_symbol} at ₹{price}",
            "symbol": clean_symbol,
            "simulated_price": price,
            "triggered_alerts": triggered_alerts,
            "alert_count": len(triggered_alerts) if triggered_alerts else 0
        }
        
    except Exception as e:
        logger.error(f"❌ Simulation failed: {e}")
        return {
            "status": "error",
            "message": f"Simulation failed: {str(e)}"
        }


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

async def _get_price_data_from_redis(symbols: List[str]) -> dict:
    """Helper to get price data from Redis for a list of symbols"""
    try:
        redis_client = redis.from_url(settings.redis_url, decode_responses=True)
        
        price_data = {}
        for symbol in symbols:
            clean_symbol = symbol.split(":")[-1] if ":" in symbol else symbol
            price = await redis_client.hget("stocks:prices", clean_symbol)
            if price:
                price_data[clean_symbol] = float(price)
            else:
                price_data[clean_symbol] = None
        
        await redis_client.close()
        return price_data
        
    except Exception as e:
        logger.error(f"Redis error: {e}")
        return {"error": str(e)}


async def subscribe_all_stocks_background(db: Session):
    """Background task to subscribe to all stocks"""
    try:
        from app.crud.stocks import get_all_symbols
        all_symbols = get_all_symbols(db)
        
        if all_symbols and _websocket_manager:
            batch_size = 50
            for i in range(0, len(all_symbols), batch_size):
                batch = all_symbols[i:i+batch_size]
                await _websocket_manager.subscribe(batch)
                logger.info(f"Background: Subscribed to {len(batch)} stocks")
                await asyncio.sleep(0.5)
            
            logger.info(f"Background: Subscribed to all {len(all_symbols)} stocks")
    except Exception as e:
        logger.error(f"Background subscription failed: {e}")


# ============================================================================
# STOCK DATABASE HELPERS
# ============================================================================

@router.get("/stocks")
def get_available_stocks(
    search: Optional[str] = Query(None, description="Search by symbol or name"),
    limit: int = Query(50, description="Number of stocks to return", ge=1, le=200),
    db: Session = Depends(database.get_db)
):
    """
    🧪 Get list of available stocks in the database
    
    This endpoint helps you find stock symbols to test with.
    
    Example:
    GET /websocket-test/stocks?search=INFY
    GET /websocket-test/stocks?limit=20
    """
    try:
        query = db.query(models.Stock)
        
        if search:
            query = query.filter(
                (models.Stock.symbol.ilike(f"%{search}%")) |
                (models.Stock.name.ilike(f"%{search}%"))
            )
        
        stocks = query.limit(limit).all()
        
        return {
            "status": "success",
            "total": len(stocks),
            "stocks": [
                {
                    "id": stock.id,
                    "symbol": stock.symbol,
                    "name": stock.name,
                    "exchange": stock.exchange,
                    "last_price": stock.last_price
                }
                for stock in stocks
            ],
            "tip": "Use symbols without exchange prefix (e.g., '26000') or with prefix (e.g., 'NSE:26000')"
        }
        
    except Exception as e:
        logger.error(f"❌ Error fetching stocks: {e}")
        return {
            "status": "error",
            "message": f"Error: {str(e)}"
        }


# ============================================================================
# WEBSOCKET CONFIGURATION ENDPOINT
# ============================================================================

@router.get("/config")
def get_websocket_config():
    """
    🔧 Get WebSocket configuration
    
    Returns the current WebSocket configuration settings.
    """
    return {
        "sdk_version": "4.1.0",
        "user_id": settings.firstock_user_id,
        "sdk_available": True,  # Will be updated when SDK is loaded
        "websocket_connected": _websocket_manager.is_connected() if _websocket_manager else False,
        "subscribed_count": len(_websocket_manager.get_subscribed_tokens()) if _websocket_manager else 0
    }