# app/services/yahoo_finance_source.py
import aiohttp
import asyncio
import time
import logging
import random
from typing import Dict, List, Optional
from dataclasses import dataclass

logger = logging.getLogger("yahoo_finance")

@dataclass
class StockPrice:
    symbol: str
    price: float
    source: str
    timestamp: float
    name: Optional[str] = None
    exchange: Optional[str] = None
    high_52w: Optional[float] = None
    low_52w: Optional[float] = None

class YahooFinanceSource:
    """Reliable YahooFinance source for Indian stocks"""
    
    name = "YahooFinance"
    
    def __init__(self):
        logger.info("🔧 Initializing YahooFinance source")
        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        ]
    
    async def fetch_batch(self, symbols: List[str]) -> Dict[str, StockPrice]:
        """Fetch prices for multiple symbols"""
        logger.info(f"🚀 YahooFinance fetching {len(symbols)} symbols: {symbols}")
        
        results = {}
        
        for symbol in symbols:
            price_data = await self._fetch_single(symbol)
            if price_data and price_data.price > 0:
                results[symbol] = price_data
                logger.info(f"✅ YahooFinance SUCCESS: {symbol} = ₹{price_data.price}")
            else:
                logger.warning(f"❌ YahooFinance FAILED: {symbol}")
            
            # Rate limiting - be respectful
            await asyncio.sleep(random.uniform(1, 2))
        
        success_rate = len(results) / len(symbols) * 100
        logger.info(f"📦 YahooFinance complete: {len(results)}/{len(symbols)} ({success_rate:.1f}%)")
        return results
    
    async def _fetch_single(self, symbol: str) -> Optional[StockPrice]:
        """Fetch single stock using chart API"""
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        
        headers = {
            "User-Agent": random.choice(self.user_agents),
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
        }
        
        async with aiohttp.ClientSession() as session:
            try:
                logger.info(f"🌐 YahooFinance requesting: {symbol}")
                async with session.get(url, headers=headers, timeout=15) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        return self._parse_response(symbol, data)
                    elif resp.status == 429:
                        logger.warning("🚫 YahooFinance rate limited")
                        return None
                    else:
                        logger.warning(f"⚠️ YahooFinance HTTP {resp.status} for {symbol}")
                        return None
                        
            except Exception as e:
                logger.error(f"💥 YahooFinance exception for {symbol}: {e}")
                return None
    
    def _parse_response(self, symbol: str, data: dict) -> Optional[StockPrice]:
        """Parse YahooFinance chart API response"""
        try:
            result = data.get('chart', {}).get('result', [])
            if not result:
                return None
            
            meta = result[0].get('meta', {})
            price = meta.get('regularMarketPrice')
            
            if not price or price <= 0:
                return None
            
            stock_price = StockPrice(
                symbol=symbol,
                price=float(price),
                source=self.name,
                timestamp=time.time(),
                name=meta.get('longName'),
                exchange=meta.get('fullExchangeName'),
                high_52w=meta.get('fiftyTwoWeekHigh'),
                low_52w=meta.get('fiftyTwoWeekLow')
            )
            
            return stock_price
            
        except Exception as e:
            logger.error(f"💥 YahooFinance parsing failed for {symbol}: {e}")
            return None