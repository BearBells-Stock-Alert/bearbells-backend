# app/tasks/price_updater.py
import asyncio
import logging
from datetime import datetime
from sqlalchemy.orm import Session
from typing import Dict, List, Optional
import json
import os

from app.crud.stocks import bulk_update_from_mappings, get_all_symbols, get_symbol_id_map
from app.database import SessionLocal
from app.services.robust_price_fetcher import RobustPriceFetcher
from app.services.yahoo_finance_source import StockPrice
from app import cache
from apscheduler.schedulers.background import BackgroundScheduler

logger = logging.getLogger("price_updater")

# Global scheduler instance
_scheduler = None

# State management for rotating batches
STATE_FILE = "price_update_state.json"

def load_update_state() -> Dict:
    """
    Load the last update state from file.
    Tracks which stocks have been updated to enable rotating batches.
    
    Returns:
        Dict: Contains last_index and total_stocks
    """
    try:
        if os.path.exists(STATE_FILE):
            with open(STATE_FILE, 'r') as f:
                state = json.load(f)
                logger.debug(f"📁 Loaded state: {state}")
                return state
    except Exception as e:
        logger.warning(f"⚠️ Failed to load state file: {e}")
    
    # Default state if file doesn't exist or error
    default_state = {"last_index": 0, "total_stocks": 0}
    logger.info("🆕 Using default state (first run)")
    return default_state

def save_update_state(last_index: int, total_stocks: int):
    """
    Save the current update state to file.
    
    Args:
        last_index (int): The index where the last update ended
        total_stocks (int): Total number of stocks in database
    """
    try:
        state = {"last_index": last_index, "total_stocks": total_stocks}
        with open(STATE_FILE, 'w') as f:
            json.dump(state, f)
        logger.debug(f"💾 Saved state: {state}")
    except Exception as e:
        logger.warning(f"⚠️ Failed to save state file: {e}")

async def get_stale_stocks(db: Session, limit: int = 40) -> List[str]:
    """
    Get stocks that haven't been updated recently.
    Prioritizes stocks that have never been updated or have old data.
    
    Args:
        db (Session): Database session
        limit (int): Maximum number of stale stocks to return
    
    Returns:
        List[str]: List of stock symbols that need updates
    """
    try:
        from app.models import Stock
        from sqlalchemy import select
        from datetime import datetime, timedelta
        
        # Stocks never updated OR updated more than 2 hours ago
        stale_time = datetime.utcnow() - timedelta(hours=2)
        
        stale_stocks = db.execute(
            select(Stock.symbol).where(
                (Stock.last_price_at.is_(None)) | 
                (Stock.last_price_at < stale_time)
            ).order_by(Stock.last_price_at.asc()).limit(limit)  # Oldest first
        ).scalars().all()
        
        logger.info(f"🕒 Found {len(stale_stocks)} stale stocks (never updated or >2 hours old)")
        return stale_stocks
        
    except Exception as e:
        logger.error(f"💥 Error finding stale stocks: {e}")
        return []

async def get_rotating_batch(db: Session, batch_size: int = 30) -> List[str]:
    """
    Get the next rotating batch of stocks.
    Ensures all stocks get updated eventually by rotating through the entire list.
    
    Args:
        db (Session): Database session
        batch_size (int): Number of stocks in this batch
    
    Returns:
        List[str]: List of stock symbols for this batch
    """
    try:
        all_symbols = get_all_symbols(db)
        if not all_symbols:
            logger.warning("📭 No symbols found for rotating batch")
            return []
        
        # Load previous state
        state = load_update_state()
        last_index = state.get("last_index", 0)
        previous_total = state.get("total_stocks", 0)
        
        # Reset rotation if database changed significantly
        if abs(previous_total - len(all_symbols)) > 100:  # More than 100 stocks changed
            logger.info("🔄 Database changed significantly, resetting rotation")
            last_index = 0
        
        # Calculate this batch's range
        start_index = last_index
        end_index = start_index + batch_size
        
        # Handle wrap-around when we reach the end of the list
        if end_index >= len(all_symbols):
            # Take from end + beginning
            batch = all_symbols[start_index:] + all_symbols[:end_index - len(all_symbols)]
            new_index = end_index - len(all_symbols)  # New position after wrap
            logger.info(f"🔄 Rotation wrapping: {start_index}-end + 0-{new_index}")
        else:
            # Normal batch in the middle
            batch = all_symbols[start_index:end_index]
            new_index = end_index
        
        # Save state for next run
        save_update_state(new_index, len(all_symbols))
        
        logger.info(f"📦 Rotating batch: positions {start_index}-{min(end_index, len(all_symbols))} of {len(all_symbols)}")
        logger.debug(f"🔍 Batch preview: {batch[:3]}...")  # Log first 3 symbols
        
        return batch
        
    except Exception as e:
        logger.error(f"💥 Error getting rotating batch: {e}")
        return []

async def update_prices_async():
    """
    Main price update function with smart batch selection.
    Strategy: Stale-First + Rotating Backup
    1. First update stocks that are stale (never updated or old data)
    2. If not enough stale stocks, fill with rotating batch
    3. This ensures all stocks get updated eventually
    """
    logger.info("🔄 STARTING SMART BATCH PRICE UPDATE")
    
    db = SessionLocal()
    try:
        # Get all symbols from database
        all_symbols = get_all_symbols(db)
        logger.info(f"📋 Database has {len(all_symbols)} total stocks")
        
        if not all_symbols:
            logger.warning("❌ No stocks found in database")
            return
        
        # STRATEGY 1: Get stale stocks (highest priority)
        stale_symbols = await get_stale_stocks(db, limit=40)
        
        # STRATEGY 2: If we don't have enough stale stocks, add rotating batch
        if len(stale_symbols) < 25:
            # Need more stocks - get rotating batch
            rotating_symbols = await get_rotating_batch(db, batch_size=30)
            
            # Combine and remove duplicates
            symbols_to_update = list(set(stale_symbols + rotating_symbols))
            
            logger.info(f"🔄 Combined strategy: {len(stale_symbols)} stale + {len(rotating_symbols)} rotating = {len(symbols_to_update)} total")
        else:
            # Enough stale stocks - use them only
            symbols_to_update = stale_symbols[:50]  # Limit to batch size
            logger.info(f"🕒 Stale-first strategy: {len(symbols_to_update)} stale stocks")
        
        # Final safety limit
        symbols_to_update = symbols_to_update[:50]
        logger.info(f"🎯 Final update batch: {len(symbols_to_update)} symbols")
        
        if symbols_to_update:
            # Fetch prices using our robust fetcher
            logger.info(f"🚀 Starting price fetch for {len(symbols_to_update)} symbols")
            fetcher = RobustPriceFetcher()
            prices = await fetcher.fetch_prices(symbols_to_update)
            
            # Update database with fetched prices
            if prices:
                await update_database_with_prices(db, prices)
                logger.info(f"✅ Successfully updated {len(prices)} stocks in database")
            else:
                logger.error("❌ No prices fetched from YahooFinance!")
        else:
            logger.info("✅ No stocks need updates at this time")
            
    except Exception as e:
        logger.error(f"💥 Price update failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
    finally:
        db.close()
        logger.info("✅ Database session closed")

def update_prices_and_check_alerts():
    """
    Combined function: Update prices then check alerts.
    Ensures alerts are checked immediately after price updates.
    """
    logger.info("🔄 STARTING COMBINED PRICE + ALERT UPDATE")
    
    try:
        # Step 1: Update prices
        update_prices_sync()
        logger.info("✅ Price update completed")
        
        # Step 2: Check alerts (now that prices are fresh)
        from app.tasks.alert_checker import check_alerts_sync
        stats = check_alerts_sync()
        logger.info(f"✅ Alert check completed: {stats['triggered']} triggered")
        
    except Exception as e:
        logger.error(f"💥 Combined update failed: {e}")
        
async def update_database_with_prices(db: Session, prices: Dict[str, StockPrice]):
    """
    Update database with fetched prices and cache them in Redis.
    
    Args:
        db (Session): Database session
        prices (Dict[str, StockPrice]): Dictionary of symbol -> price data
    """
    logger.info("💾 Updating database with fetched prices...")
    
    try:
        symbol_map = get_symbol_id_map(db)
        now = datetime.utcnow()
        mappings = []
        updated_count = 0
        
        for symbol, price_data in prices.items():
            if symbol not in symbol_map:
                logger.warning(f"⚠️ Symbol {symbol} not found in database, skipping")
                continue
                
            stock_id = symbol_map[symbol]
            
            # Prepare database update mapping
            mapping = {
                "id": stock_id,
                "last_price": price_data.price,
                "last_price_at": now,
            }
            
            # Update additional fields if available from YahooFinance
            if price_data.name:
                mapping["name"] = price_data.name
            if price_data.exchange:
                mapping["exchange"] = price_data.exchange
            if price_data.high_52w:
                mapping["fifty_two_week_high"] = price_data.high_52w
            if price_data.low_52w:
                mapping["fifty_two_week_low"] = price_data.low_52w
            
            mappings.append(mapping)
            updated_count += 1
            
            # Update Redis cache (async)
            try:
                await cache.cache_price(symbol, price_data.price, ts=int(now.timestamp()))
                logger.info(f"   ✅ Updated & Cached {symbol}: ₹{price_data.price}")
            except Exception as e:
                logger.warning(f"⚠️ Cache update failed for {symbol}: {e}")
        
        # Perform bulk database update (much faster than individual updates)
        if mappings:
            logger.info(f"💾 Performing bulk update for {len(mappings)} stocks")
            bulk_update_from_mappings(db, mappings)
            logger.info(f"🎉 Successfully updated {updated_count} stocks in database")
        else:
            logger.warning("⚠️ No stock mappings to update in database")
            
    except Exception as e:
        logger.error(f"💥 Database update failed: {e}")
        import traceback
        logger.error(traceback.format_exc())

def update_prices_sync():
    """
    Synchronous wrapper for async price update.
    Required by APScheduler which needs sync functions.
    """
    logger.info("🔄 Starting synchronous price update wrapper")
    
    try:
        # Create new event loop for this thread
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(update_prices_async())
        loop.close()
        logger.info("✅ Synchronous price update completed")
    except Exception as e:
        logger.error(f"💥 Synchronous price update failed: {e}")
        import traceback
        logger.error(traceback.format_exc())

def start_scheduler():
    """
    Start the background scheduler for both price updates and alert checks.
    """
    global _scheduler
    logger.info("🚀 Starting background scheduler")
    
    if _scheduler and _scheduler.running:
        logger.warning("⚠️ Scheduler is already running")
        return
    
    try:
        _scheduler = BackgroundScheduler()
        
        # JOB 1: Price updates every 10 minutes
        _scheduler.add_job(
            func=update_prices_sync,
            trigger="interval",
            minutes=10,
            id='price_update_job',
            name='Stock Price Update',
            replace_existing=True
        )
        logger.info("✅ Scheduled: Price updates (every 10 minutes)")
        
        # JOB 2: Alert checks every 3 minutes (MORE FREQUENT)
        from app.tasks.alert_checker import check_alerts_sync
        _scheduler.add_job(
            func=check_alerts_sync,
            trigger="interval",
            minutes=30,
            id='alert_check_job',
            name='Alert Checking',
            replace_existing=True
        )
        logger.info("✅ Scheduled: Alert checks (every 3 minutes)")
        
        _scheduler.start()
        logger.info("✅ Background scheduler started successfully")
        
    except Exception as e:
        logger.error(f"💥 Failed to start scheduler: {e}")

def stop_scheduler():
    """
    Stop the background price update scheduler.
    """
    global _scheduler
    logger.info("🛑 Stopping price update scheduler")
    
    if _scheduler and _scheduler.running:
        _scheduler.shutdown()
        logger.info("✅ Price update scheduler stopped")
    else:
        logger.warning("⚠️ Scheduler is not running")

def test_yahoo_finance():
    """
    Test function to verify YahooFinance is working.
    Tests with popular Indian stocks.
    """
    logger.info("🧪 TESTING YAHOOFINANCE WITH POPULAR STOCKS")
    
    test_symbols = [
        "RELIANCE.NS", "TCS.NS", "INFY.NS", 
        "HDFCBANK.NS", "HINDUNILVR.NS"
    ]
    
    async def test_async():
        fetcher = RobustPriceFetcher()
        prices = await fetcher.fetch_prices(test_symbols)
        
        logger.info("🎯 TEST RESULTS:")
        for symbol, data in prices.items():
            logger.info(f"   ✅ {symbol}: ₹{data.price}")
            if data.name:
                logger.info(f"      Company: {data.name}")
        
        success_rate = len(prices) / len(test_symbols) * 100
        logger.info(f"📊 SUCCESS RATE: {success_rate:.1f}%")
        return prices
    
    return asyncio.run(test_async())

def get_update_status():
    """
    Get current status of the rotating update system.
    Useful for monitoring progress through all stocks.
    """
    state = load_update_state()
    db = SessionLocal()
    
    try:
        all_symbols = get_all_symbols(db)
        total_stocks = len(all_symbols)
        last_index = state.get("last_index", 0)
        
        # Calculate progress percentage
        if total_stocks > 0:
            progress = (last_index / total_stocks) * 100
        else:
            progress = 0
        
        # Estimate time to complete full rotation
        batches_needed = total_stocks / 50  # Assuming 50 stocks per batch
        time_per_batch = 10  # minutes
        estimated_hours = (batches_needed * time_per_batch) / 60
        
        return {
            "total_stocks": total_stocks,
            "last_update_index": last_index,
            "progress_percent": round(progress, 1),
            "stocks_updated": last_index,
            "stocks_remaining": max(0, total_stocks - last_index),
            "estimated_completion_hours": round(estimated_hours, 1),
            "next_batch_size": min(50, total_stocks - last_index),
            "state_file": STATE_FILE
        }
    finally:
        db.close()

if __name__ == "__main__":
    # Manual test
    test_yahoo_finance()