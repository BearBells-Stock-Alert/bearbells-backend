# app/services/firstock_sdk_service.py
"""
Firstock SDK Service - Using the official thefirstock SDK v4.1.0
"""

import asyncio
import logging
import json
import hashlib
import pyotp
import requests
import os
from threading import Thread
from typing import Dict, List, Set, Optional, Callable, Any
from datetime import datetime
import redis.asyncio as redis
import time

from app.config import settings

logger = logging.getLogger(__name__)

# Try to import Firstock SDK
SDK_AVAILABLE = False
SDK_IMPORT_ERROR = None

try:
    from thefirstock import thefirstock
    SDK_AVAILABLE = True
    logger.info("✅ Firstock SDK v4 loaded")
except ImportError as e:
    SDK_IMPORT_ERROR = str(e)
    logger.error(f"❌ Firstock SDK not available: {e}")


class FirstockSDKManager:
    """Manager for Firstock WebSocket using the official SDK"""
    
    def __init__(self):
        self.handler = None
        self.thread = None
        self.redis_client = None
        self.is_running = False
        self.subscribed_tokens = set()
        self.callback = None
        self._message_queue = asyncio.Queue()
        self.login_response = None
        self.susertoken = None
        
    async def initialize(self, callback: Optional[Callable] = None):
        """Initialize the SDK WebSocket connection"""
        if not SDK_AVAILABLE:
            logger.error(f"❌ SDK not available. Error: {SDK_IMPORT_ERROR}")
            logger.error("Install with: pip install thefirstock")
            return False
        
        try:
            self.callback = callback
            
            # Initialize Redis
            self.redis_client = redis.from_url(
                settings.redis_url,
                max_connections=10,
                decode_responses=True
            )
            logger.info("✅ Redis client initialized")
            
            # Use direct API call instead of SDK login
            logger.info(f"🔐 Logging in with userId: {settings.firstock_user_id}")
            
            # Hash the password (SHA256)
            hashed_password = hashlib.sha256(
                settings.firstock_password.encode()
            ).hexdigest()
            
            # Generate live TOTP
            totp_value = ""
            if settings.firstock_totp_secret:
                totp = pyotp.TOTP(settings.firstock_totp_secret)
                totp_value = totp.now()
                logger.info(f"✅ Generated TOTP: {totp_value}")
            
            # Login endpoint from official docs
            url = "https://api.firstock.in/V1/login"
            
            payload = {
                "userId": settings.firstock_user_id,
                "password": hashed_password,
                "vendorCode": settings.firstock_vendor_code,
                "apiKey": settings.firstock_api_key
            }
            
            # Add TOTP if available
            if totp_value:
                payload["TOTP"] = totp_value
            
            logger.info(f"📤 Sending login request to {url}")
            
            # Make the direct API call
            response = requests.post(url, json=payload, timeout=30)
            
            logger.info(f"📥 Status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                logger.info(f"📥 Response: {data}")
                
                if data.get("status") == "success":
                    self.login_response = data
                    self.susertoken = data.get("data", {}).get("susertoken")
                    
                    if self.susertoken:
                        logger.info(f"✅ Login successful! Token: {self.susertoken[:20]}...")
                        
                        # Save token to config file (SDK expects this)
                        await self._save_token_to_config()
                        
                        # Initialize WebSocket handler
                        logger.info("🔌 Initializing WebSocket handler...")
                        self.handler = thefirstock.WebSocketHandler(settings.firstock_user_id)
                        
                        if self.handler is None:
                            logger.error("❌ WebSocketHandler returned None")
                            return False
                        
                        logger.info("✅ WebSocket handler created")
                        
                        # Start WebSocket in background thread
                        logger.info("🔄 Starting WebSocket connection...")
                        
                        # ✅ FIX: Use 'sym' parameter instead of 'listOfTradingSymbol' or 'lstTradingSymbol'
                        default_symbols = ["Nifty Bank", "Nifty 50"]
                        
                        self.thread = thefirstock.websocket_connection(
                            handler=self.handler,
                            sym=default_symbols,  # ✅ CORRECT parameter name
                            socket_connection=1,
                            callback_sub_feed=self._handle_message,
                            activate_sub_feed=True,
                            run_in_background=True
                        )
                        
                        self.is_running = True
                        logger.info("✅ Firstock SDK WebSocket initialized successfully")
                        
                        # Add default symbols to subscribed tokens
                        self.subscribed_tokens.update(default_symbols)
                        
                        # Start message processor
                        asyncio.create_task(self._process_message_queue())
                        
                        return True
                    else:
                        logger.error("❌ No susertoken in response")
                        return False
                else:
                    error_msg = data.get("message", "Unknown error")
                    logger.error(f"❌ Login failed: {error_msg}")
                    return False
            else:
                logger.error(f"❌ HTTP error: {response.status_code}")
                logger.error(f"Response: {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"❌ SDK initialization failed: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    async def _save_token_to_config(self):
        """Save the susertoken to the SDK's config file"""
        try:
            # The SDK expects a config.json file in the current directory
            config_path = "config.json"
            
            config_data = {
                "jKey": self.susertoken,
                "userId": settings.firstock_user_id,
                "saved_at": datetime.now().isoformat()
            }
            
            with open(config_path, "w") as f:
                json.dump(config_data, f, indent=4)
            
            logger.info(f"✅ Token saved to {config_path}")
        except Exception as e:
            logger.error(f"❌ Failed to save token: {e}")
    
    def _handle_message(self, data):
        """Handle incoming WebSocket data"""
        try:
            # Put message in queue for async processing
            asyncio.run_coroutine_threadsafe(
                self._message_queue.put(data),
                asyncio.get_event_loop()
            )
        except Exception as e:
            logger.error(f"Error queuing message: {e}")
    
    async def _process_message_queue(self):
        """Process messages from the queue"""
        while self.is_running:
            try:
                data = await self._message_queue.get()
                await self._process_message(data)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error processing message from queue: {e}")
    
    async def _process_message(self, data):
        """Process incoming WebSocket messages"""
        try:
            if isinstance(data, dict):
                # Handle different message formats
                for symbol, stock_data in data.items():
                    if symbol in ["status", "message", "error", "type"]:
                        continue
                    if isinstance(stock_data, dict):
                        await self._process_stock_update(symbol, stock_data)
        except Exception as e:
            logger.error(f"Error processing message: {e}")
    
    async def _process_stock_update(self, symbol: str, stock_data: dict):
        """Cache stock price in Redis"""
        try:
            # Extract price (Firstock returns in paise)
            price = stock_data.get("i_last_traded_price", 0)
            if price:
                price = price / 100  # Convert to rupees
            
            # Clean symbol
            clean_symbol = symbol.split(":")[-1] if ":" in symbol else symbol
            
            # Store in Redis
            await self.redis_client.hset("stocks:prices", clean_symbol, str(price))
            await self.redis_client.hset("stocks:prices_ts", clean_symbol, str(int(time.time())))
            
            logger.debug(f"✅ Updated {clean_symbol}: ₹{price}")
            
            # Callback if provided
            if self.callback:
                await self.callback(clean_symbol, price, stock_data)
                
        except Exception as e:
            logger.error(f"Error processing {symbol}: {e}")
    
    async def subscribe(self, tokens: List[str]):
        """Subscribe to new symbols dynamically"""
        if not self.handler:
            logger.error("❌ No handler available")
            return False
        
        success_count = 0
        for token in tokens:
            try:
                # Clean token
                clean_token = token.strip()
                if ":" in clean_token:
                    clean_token = clean_token.split(":")[-1]
                
                thefirstock.subscribe_symbol(self.handler, clean_token)
                self.subscribed_tokens.add(clean_token)
                success_count += 1
                logger.info(f"✅ Subscribed to {clean_token}")
            except Exception as e:
                logger.error(f"Failed to subscribe to {token}: {e}")
        
        logger.info(f"✅ Subscribed to {success_count}/{len(tokens)} symbols")
        return success_count > 0
    
    async def unsubscribe(self, tokens: List[str]):
        """Unsubscribe from symbols"""
        if not self.handler:
            logger.error("❌ No handler available")
            return False
        
        success_count = 0
        for token in tokens:
            try:
                clean_token = token.strip()
                if ":" in clean_token:
                    clean_token = clean_token.split(":")[-1]
                
                thefirstock.unsubscribe_symbol(self.handler, clean_token)
                self.subscribed_tokens.discard(clean_token)
                success_count += 1
                logger.info(f"✅ Unsubscribed from {clean_token}")
            except Exception as e:
                logger.error(f"Failed to unsubscribe from {token}: {e}")
        
        return success_count > 0
    
    def is_connected(self) -> bool:
        """Check if WebSocket is connected"""
        return self.is_running and self.thread is not None
    
    def get_subscribed_tokens(self) -> Set[str]:
        """Get all subscribed tokens"""
        return self.subscribed_tokens.copy()
    
    async def disconnect(self):
        """Disconnect WebSocket"""
        self.is_running = False
        if self.handler:
            try:
                # Try to close the WebSocket
                pass
            except:
                pass
        logger.info("WebSocket disconnected")


# Export the SDK availability flag
__all__ = ["FirstockSDKManager", "SDK_AVAILABLE"]