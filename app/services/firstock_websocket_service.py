# app/services/firstock_websocket_service.py
import asyncio
import json
import hashlib
import logging
import aiohttp
import websockets
import pyotp
from typing import Dict, List, Set, Optional
from datetime import datetime
import redis.asyncio as redis
from app.config import settings

logger = logging.getLogger(__name__)

class FirstockWebSocketManager:
    def __init__(self):
        self.websocket = None
        self.subscribed_tokens: Set[str] = set()
        self.redis_client = None
        self.is_running = False
        self.reconnect_attempts = 0
        self.max_reconnect_attempts = getattr(settings, 'firstock_reconnect_attempts', 5)
        self.should_stop = False
        self.listen_task = None
        
    async def initialize(self):
        """Initialize Redis connection and start WebSocket"""
        try:
            self.redis_client = redis.from_url(
                settings.redis_url,
                max_connections=getattr(settings, 'redis_max_connections', 10),
                decode_responses=True
            )
            logger.info("✅ Redis client initialized for WebSocket")
            
            # Start WebSocket connection
            await self.connect()
            
            # Start heartbeat check
            asyncio.create_task(self._heartbeat_check())
            
        except Exception as e:
            logger.error(f"❌ WebSocket initialization failed: {e}")
            raise
    
    async def connect(self):
        """Establish WebSocket connection to Firstock"""
        try:
            # Get susertoken via login API
            susertoken = await self._get_susertoken()
            
            # WebSocket URL with credentials
            ws_url = f"{settings.firstock_ws_url}?userId={settings.firstock_user_id}&jKey={susertoken}"
            
            logger.info(f"Connecting to Firstock WebSocket...")
            
            self.websocket = await websockets.connect(
                ws_url,
                ping_interval=getattr(settings, 'firstock_ping_interval', 20),
                ping_timeout=getattr(settings, 'firstock_ping_timeout', 10)
            )
            
            self.is_running = True
            self.reconnect_attempts = 0
            logger.info("✅ Connected to Firstock WebSocket")
            
            # Start listening for messages
            if self.listen_task:
                self.listen_task.cancel()
            
            self.listen_task = asyncio.create_task(self._listen())
            
        except Exception as e:
            logger.error(f"❌ WebSocket connection failed: {e}")
            await self._handle_reconnection()
    
    async def _get_susertoken(self) -> str:
        """Authenticate and get susertoken from Firstock"""
        try:
            # Hash password
            hashed_password = hashlib.sha256(
                settings.firstock_password.encode()
            ).hexdigest()
            
            # Generate TOTP if secret is available
            totp_code = ""
            if settings.firstock_totp_secret:
                totp = pyotp.TOTP(settings.firstock_totp_secret)
                totp_code = totp.now()
                logger.info(f"Generated TOTP: {totp_code}")
            
            payload = {
                "userId": settings.firstock_user_id,
                "password": hashed_password,
                "TOTP": totp_code,
                "source": "API",
                "vendorCode": settings.firstock_vendor_code,
                "apiKey": settings.firstock_api_key
            }
            
            logger.info(f"Logging in with userId: {settings.firstock_user_id}")
            
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    settings.firstock_login_url,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    data = await response.json()
                    
                    if data.get("status") == "success" and data.get("data", {}).get("susertoken"):
                        susertoken = data["data"]["susertoken"]
                        logger.info("✅ Successfully obtained susertoken")
                        return susertoken
                    else:
                        error_msg = data.get("message", "Unknown error")
                        raise Exception(f"Login failed: {error_msg}")
                        
        except Exception as e:
            logger.error(f"❌ Authentication failed: {e}")
            raise
    
    async def subscribe(self, tokens: List[str]):
        """Subscribe to stock tokens"""
        if not self.websocket or not self.is_running:
            logger.warning("WebSocket not connected, attempting to reconnect...")
            await self.connect()
            await asyncio.sleep(1)  # Wait for connection to stabilize
        
        try:
            # Convert tokens to Firstock format (NSE:26000)
            formatted_tokens = []
            for token in tokens:
                # If token doesn't have exchange prefix, add NSE by default
                if ":" not in token:
                    formatted_tokens.append(f"NSE:{token}")
                else:
                    formatted_tokens.append(token)
            
            # Format tokens (e.g., "NSE:26000|BSE:1")
            token_str = "|".join(formatted_tokens)
            
            subscribe_msg = {
                "action": "subscribe",
                "tokens": token_str
            }
            
            await self.websocket.send(json.dumps(subscribe_msg))
            self.subscribed_tokens.update(formatted_tokens)
            logger.info(f"✅ Subscribed to {len(formatted_tokens)} tokens")
            
        except Exception as e:
            logger.error(f"❌ Subscription failed: {e}")
            raise
    
    async def unsubscribe(self, tokens: List[str]):
        """Unsubscribe from stock tokens"""
        if not self.websocket:
            logger.warning("WebSocket not connected, cannot unsubscribe")
            return
        
        try:
            formatted_tokens = []
            for token in tokens:
                if ":" not in token:
                    formatted_tokens.append(f"NSE:{token}")
                else:
                    formatted_tokens.append(token)
            
            token_str = "|".join(formatted_tokens)
            
            unsubscribe_msg = {
                "action": "unsubscribe",
                "tokens": token_str
            }
            
            await self.websocket.send(json.dumps(unsubscribe_msg))
            self.subscribed_tokens.difference_update(formatted_tokens)
            logger.info(f"✅ Unsubscribed from {len(formatted_tokens)} tokens")
            
        except Exception as e:
            logger.error(f"❌ Unsubscription failed: {e}")
    
    async def _listen(self):
        """Listen for incoming WebSocket messages"""
        while self.is_running and not self.should_stop:
            try:
                message = await self.websocket.recv()
                data = json.loads(message)
                
                # Process each stock's data
                for symbol, stock_data in data.items():
                    await self._process_stock_update(symbol, stock_data)
                    
            except websockets.exceptions.ConnectionClosed:
                logger.warning("⚠️ WebSocket connection closed")
                if not self.should_stop:
                    await self._handle_reconnection()
                break
            except json.JSONDecodeError as e:
                logger.error(f"❌ JSON decode error: {e}")
            except Exception as e:
                logger.error(f"❌ Error processing message: {e}")
    
    async def _process_stock_update(self, symbol: str, stock_data: dict):
        """Process and cache stock price updates"""
        try:
            # Extract relevant fields (Firstock returns prices in paise)
            price = stock_data.get("i_last_traded_price", 0) / 100  # Convert to rupees
            high = stock_data.get("i_high_price", 0) / 100
            low = stock_data.get("i_low_price", 0) / 100
            volume = stock_data.get("i_volume_traded_today", 0)
            timestamp = stock_data.get("i_feed_time", 0)
            last_trade_time = stock_data.get("i_last_trade_time", 0)
            open_interest = stock_data.get("i_open_interest", 0)
            closing_price = stock_data.get("i_closing_price", 0) / 100
            
            # Clean symbol (remove exchange prefix if present)
            clean_symbol = symbol.split(":")[-1] if ":" in symbol else symbol
            
            # Update Redis with live price
            await self.redis_client.hset(
                "stocks:prices",
                clean_symbol,
                str(price)
            )
            
            # Update timestamp
            await self.redis_client.hset(
                "stocks:prices_ts",
                clean_symbol,
                str(timestamp)
            )
            
            # Store additional metadata
            metadata = {
                "high": str(high),
                "low": str(low),
                "volume": str(volume),
                "last_trade_time": str(last_trade_time),
                "open_interest": str(open_interest),
                "closing_price": str(closing_price),
                "last_updated": str(datetime.now().isoformat())
            }
            
            # Store in Redis hash
            await self.redis_client.hset(
                f"stocks:meta:{clean_symbol}",
                mapping=metadata
            )
            
            # Set TTL for cache (refresh on every update)
            await self.redis_client.expire(f"stocks:meta:{clean_symbol}", 180)
            
            logger.debug(f"✅ Updated price for {clean_symbol}: ₹{price}")
            
        except Exception as e:
            logger.error(f"❌ Error processing stock {symbol}: {e}")
    
    async def _heartbeat_check(self):
        """Periodic heartbeat to check connection health"""
        while self.is_running and not self.should_stop:
            await asyncio.sleep(30)
            
            if not self.websocket or not self.is_running:
                logger.warning("⚠️ WebSocket connection lost, reconnecting...")
                await self.connect()
    
    async def _handle_reconnection(self):
        """Handle reconnection with exponential backoff"""
        if self.should_stop:
            return
            
        if self.reconnect_attempts >= self.max_reconnect_attempts:
            logger.error(f"❌ Max reconnection attempts ({self.max_reconnect_attempts}) reached")
            self.is_running = False
            return
        
        wait_time = min(2 ** self.reconnect_attempts, 60)
        self.reconnect_attempts += 1
        
        logger.info(f"⏳ Reconnecting in {wait_time} seconds... (Attempt {self.reconnect_attempts})")
        await asyncio.sleep(wait_time)
        await self.connect()
    
    async def disconnect(self):
        """Gracefully disconnect WebSocket"""
        self.should_stop = True
        self.is_running = False
        
        if self.listen_task:
            self.listen_task.cancel()
            
        if self.websocket:
            await self.websocket.close()
            logger.info("WebSocket connection closed")
    
    def is_connected(self) -> bool:
        """Check if WebSocket is connected"""
        return self.is_running and self.websocket is not None
    
    def get_subscribed_tokens(self) -> Set[str]:
        """Get all subscribed tokens"""
        return self.subscribed_tokens.copy()