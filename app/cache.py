"""
Redis caching helpers for stock prices and metadata.
Async implementation using redis.asyncio for FastAPI lifespan.
"""

import json
import redis.asyncio as redis
from typing import Optional, Tuple
from app.config import REDIS_URL

# Global Redis client (initialized at app startup)
redis_client: Optional[redis.Redis] = None

# --------------------------
# Lifecycle
# --------------------------

async def init_redis():
    """
    Initialize Redis connection at app startup.
    """
    global redis_client
    try:
        redis_client = redis.from_url(REDIS_URL, decode_responses=True)
        pong = await redis_client.ping()
        if pong:
            print("✅ Connected to Redis")
    except Exception as e:
        print(f"❌ Redis connection failed: {e}")
        redis_client = None

async def close_redis():
    """
    Gracefully close Redis connection at app shutdown.
    """
    global redis_client
    if redis_client:
        try:
            await redis_client.close()
            print("🛑 Redis connection closed")
        except Exception as e:
            print(f"⚠️ Error closing Redis: {e}")
        finally:
            redis_client = None

# --------------------------
# Helpers for stock caching
# --------------------------

STOCK_PRICE_HASH = "stocks:prices"
STOCK_PRICE_TS_HASH = "stocks:prices_ts"
STOCK_META_PREFIX = "stocks:meta:"

async def cache_price(symbol: str, price: float, ts: Optional[int] = None) -> None:
    """
    Cache a stock price and its timestamp.
    Falls back silently if Redis is unavailable.
    """
    if not redis_client:
        return
    try:
        await redis_client.hset(STOCK_PRICE_HASH, symbol, str(price))
        timestamp = ts if ts else int((await redis_client.time())[0])
        await redis_client.hset(STOCK_PRICE_TS_HASH, symbol, str(timestamp))
    except Exception as e:
        print(f"⚠️ Failed to cache price for {symbol}: {e}")

async def get_cached_price(symbol: str) -> Tuple[Optional[float], Optional[int]]:
    """
    Retrieve cached price and timestamp for a stock.
    Returns (price, timestamp) or (None, None) if not available.
    """
    if not redis_client:
        return None, None
    try:
        price_str = await redis_client.hget(STOCK_PRICE_HASH, symbol)
        ts_str = await redis_client.hget(STOCK_PRICE_TS_HASH, symbol)
        if price_str is None:
            return None, None
        return float(price_str), int(ts_str) if ts_str else None
    except Exception as e:
        print(f"⚠️ Failed to get cached price for {symbol}: {e}")
        return None, None

async def cache_metadata(symbol: str, meta: dict, ttl: int = 180) -> None:
    """
    Cache stock metadata (JSON serialized) with TTL.
    """
    if not redis_client:
        return
    try:
        key = STOCK_META_PREFIX + symbol
        await redis_client.set(key, json.dumps(meta), ex=ttl)
    except Exception as e:
        print(f"⚠️ Failed to cache metadata for {symbol}: {e}")

async def get_cached_metadata(symbol: str) -> Optional[dict]:
    """
    Retrieve cached metadata for a stock.
    Returns dict or None.
    """
    if not redis_client:
        return None
    try:
        key = STOCK_META_PREFIX + symbol
        meta_json = await redis_client.get(key)
        return json.loads(meta_json) if meta_json else None
    except Exception as e:
        print(f"⚠️ Failed to get cached metadata for {symbol}: {e}")
        return None
