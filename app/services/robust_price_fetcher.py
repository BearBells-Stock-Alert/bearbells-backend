# # app/services/robust_price_fetcher.py
# import asyncio
# import aiohttp
# import time
# import logging
# import random
# from typing import List, Dict, Any, Optional, Tuple
# from dataclasses import dataclass
# from sqlalchemy.orm import Session
# from sqlalchemy import and_, or_

# from app.config import (
#     ALPHA_VANTAGE_API_KEY, TWELVE_DATA_API_KEY, 
#     FINNHUB_API_KEY, PRICE_REQUEST_TIMEOUT
# )
# from app.models import Stock

# # Set up detailed logging
# logger = logging.getLogger("robust_price_fetcher")
# logger.setLevel(logging.INFO)  # Ensure it's set to INFO level

# # Create console handler with formatting
# handler = logging.StreamHandler()
# handler.setLevel(logging.INFO)
# formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
# handler.setFormatter(formatter)
# logger.addHandler(handler)

# @dataclass
# class EnhancedStockPrice:
#     symbol: str
#     price: float
#     source: str
#     timestamp: float
#     name: Optional[str] = None
#     exchange: Optional[str] = None
#     high_52w: Optional[float] = None
#     low_52w: Optional[float] = None
#     market_cap: Optional[float] = None
#     pe_ratio: Optional[float] = None
#     dividend_yield: Optional[float] = None
#     sector: Optional[str] = None

#     def __str__(self):
#         return f"StockPrice(symbol={self.symbol}, price={self.price}, source={self.source}, name={self.name})"

# class MultiSourcePriceFetcher:
#     def __init__(self, db_session: Session = None):
#         logger.info("🔄 Initializing MultiSourcePriceFetcher...")
#         self.sources = [
#             AlphaVantageSource(),
#             TwelveDataSource(),
#             FinnhubSource(),
#             YahooFinanceSource(),
#         ]
#         self.source_priority = {}
#         self.db_session = db_session
#         logger.info(f"✅ MultiSourcePriceFetcher initialized with {len(self.sources)} sources")

#     async def fetch_prices(self, symbols: List[str]) -> Dict[str, EnhancedStockPrice]:
#         """Fetch prices using multiple sources with intelligent fallback"""
#         logger.info(f"🚀 STARTING price fetch for {len(symbols)} symbols: {symbols}")
        
#         if not symbols:
#             logger.warning("❌ No symbols provided to fetch_prices")
#             return {}
            
#         results = {}
#         remaining_symbols = symbols.copy()
        
#         # Sort sources by recent success rate
#         prioritized_sources = self._get_prioritized_sources()
#         logger.info(f"📊 Source priority: {[s.name for s in prioritized_sources]}")
        
#         for source in prioritized_sources:
#             if not remaining_symbols:
#                 logger.info("✅ All symbols fetched, stopping source iteration")
#                 break
                
#             logger.info(f"🔄 Trying {source.name} for {len(remaining_symbols)} remaining symbols: {remaining_symbols[:5]}...")

#             try:
#                 source_results = await source.fetch_batch(remaining_symbols)
#                 logger.info(f"📦 {source.name} returned {len(source_results)} results")
                
#                 successful_symbols = []
#                 for symbol, price_data in source_results.items():
#                     if symbol in remaining_symbols and price_data.price > 0:
#                         results[symbol] = price_data
#                         successful_symbols.append(symbol)
#                         logger.info(f"✅ {source.name} successfully fetched {symbol}: ₹{price_data.price}")

#                 # Update source success tracking
#                 success_rate = len(successful_symbols) / len(remaining_symbols) if remaining_symbols else 0
#                 self._update_source_priority(source.name, success_rate)
#                 logger.info(f"📈 {source.name} success rate: {success_rate:.1%}")
                
#                 # Remove successful symbols
#                 remaining_symbols = [s for s in remaining_symbols if s not in successful_symbols]
#                 logger.info(f"📋 Remaining symbols after {source.name}: {len(remaining_symbols)}")
                
#                 if source_results:
#                     await asyncio.sleep(1)  # Brief pause between sources
                    
#             except Exception as e:
#                 logger.error(f"💥 {source.name} failed: {str(e)}")
#                 self._update_source_priority(source.name, 0.0)
#                 continue
        
#         success_rate = len(results) / len(symbols) * 100
#         logger.info(f"🎉 MULTI-SOURCE FETCH COMPLETE: {len(results)}/{len(symbols)} ({success_rate:.1f}%)")
        
#         # Log detailed results
#         for symbol, data in results.items():
#             logger.info(f"📊 FINAL RESULT - {symbol}: ₹{data.price} via {data.source}")
        
#         if remaining_symbols:
#             logger.warning(f"⚠️ Failed to fetch {len(remaining_symbols)} symbols: {remaining_symbols}")
        
#         return results
    
#     async def fetch_prices_for_portfolio_stocks(self, user_id: int = None) -> Dict[str, EnhancedStockPrice]:
#         """Fetch prices for stocks that are in user portfolios or have active alerts"""
#         logger.info("🏦 Starting portfolio stocks price fetch...")
        
#         if not self.db_session:
#             logger.error("❌ Database session required for portfolio stock fetching")
#             raise ValueError("Database session required for portfolio stock fetching")
        
#         try:
#             # Get symbols from portfolio items and alerts
#             from sqlalchemy import distinct, select
            
#             stock_symbols_query = select(distinct(Stock.symbol))
#             conditions = []
            
#             if user_id:
#                 logger.info(f"👤 Fetching stocks for user_id: {user_id}")
#                 from app.models import PortfolioItem
#                 user_portfolio_stocks = select(distinct(PortfolioItem.stock_id)).where(
#                     PortfolioItem.user_id == user_id
#                 )
#                 conditions.append(Stock.id.in_(user_portfolio_stocks))
#             else:
#                 logger.info("👥 Fetching stocks for all users")
#                 from app.models import PortfolioItem, Alert
#                 active_stocks = select(distinct(PortfolioItem.stock_id)).where(
#                     PortfolioItem.enabled == True
#                 ).union(
#                     select(distinct(Alert.stock_id)).where(
#                         and_(Alert.enabled == True, Alert.stock_id.isnot(None))
#                     )
#                 )
#                 conditions.append(Stock.id.in_(active_stocks))
            
#             # Also include stocks that haven't been updated recently
#             from datetime import datetime, timedelta
#             stale_time = datetime.utcnow() - timedelta(minutes=15)
#             conditions.append(or_(
#                 Stock.last_price_at.is_(None),
#                 Stock.last_price_at < stale_time
#             ))
            
#             stock_symbols_query = stock_symbols_query.where(and_(*conditions))
            
#             # Execute query
#             symbols = [row[0] for row in self.db_session.execute(stock_symbols_query).all()]
#             logger.info(f"📋 Found {len(symbols)} stocks needing updates: {symbols}")
            
#             if not symbols:
#                 logger.info("✅ No stocks need price updates")
#                 return {}
            
#             return await self.fetch_prices(symbols)
            
#         except Exception as e:
#             logger.error(f"💥 Error in fetch_prices_for_portfolio_stocks: {str(e)}")
#             raise
    
#     def _get_prioritized_sources(self):
#         """Sort sources by recent success rate"""
#         default_priority = {source.name: 0.5 for source in self.sources}
#         current_priority = {**default_priority, **self.source_priority}
        
#         prioritized = sorted(self.sources, 
#                            key=lambda s: current_priority.get(s.name, 0.5), 
#                            reverse=True)
#         logger.debug(f"Source priorities: {current_priority}")
#         return prioritized
    
#     def _update_source_priority(self, source_name: str, success_rate: float):
#         """Update source success tracking with exponential smoothing"""
#         current = self.source_priority.get(source_name, 0.5)
#         new_priority = 0.7 * current + 0.3 * success_rate
#         self.source_priority[source_name] = new_priority
#         logger.debug(f"Updated {source_name} priority: {current:.3f} -> {new_priority:.3f}")

# class AlphaVantageSource:
#     name = "AlphaVantage"
    
#     def __init__(self):
#         logger.info(f"🔧 Initializing {self.name} source")
#         self.api_key = ALPHA_VANTAGE_API_KEY
#         self.base_url = "https://www.alphavantage.co/query"
#         self.requests_per_minute = 5
#         self.last_request_times = []
#         logger.info(f"✅ {self.name} source initialized (API key: {'***' if self.api_key and self.api_key != 'demo' else 'NOT SET'})")
    
#     async def fetch_batch(self, symbols: List[str]) -> Dict[str, EnhancedStockPrice]:
#         logger.info(f"🚀 {self.name} fetching batch of {len(symbols)} symbols: {symbols}")
#         results = {}
        
#         for symbol in symbols[:5]:
#             logger.info(f"🔄 {self.name} processing {symbol}")
            
#             if await self._rate_limit():
#                 logger.info(f"📡 {self.name} fetching data for {symbol}")
#                 price_data = await self._fetch_single(symbol)
                
#                 if price_data and price_data.price > 0:
#                     results[symbol] = price_data
#                     logger.info(f"✅ {self.name} SUCCESS for {symbol}: ₹{price_data.price}")
#                 else:
#                     logger.warning(f"❌ {self.name} FAILED for {symbol}: No valid price data")
                
#                 logger.info(f"⏳ {self.name} waiting 12 seconds for rate limit...")
#                 await asyncio.sleep(12)
#             else:
#                 logger.warning(f"🚫 {self.name} rate limit reached, stopping batch")
#                 break
        
#         logger.info(f"📦 {self.name} batch complete: {len(results)}/{len(symbols)} successful")
#         return results
    
#     async def _rate_limit(self) -> bool:
#         now = time.time()
#         self.last_request_times = [t for t in self.last_request_times if now - t < 60]
        
#         if len(self.last_request_times) >= self.requests_per_minute:
#             logger.warning(f"🚫 {self.name} rate limit reached ({len(self.last_request_times)} requests in last 60s)")
#             return False
        
#         self.last_request_times.append(now)
#         logger.debug(f"📊 {self.name} rate limit: {len(self.last_request_times)}/{self.requests_per_minute} requests")
#         return True
    
#     async def _fetch_single(self, symbol: str) -> Optional[EnhancedStockPrice]:
#         clean_symbol = symbol.replace('.NS', '').replace('.BO', '')
#         logger.debug(f"🔍 {self.name} converting {symbol} -> {clean_symbol}")
        
#         # Fetch quote data
#         quote_params = {
#             'function': 'GLOBAL_QUOTE',
#             'symbol': clean_symbol,
#             'apikey': self.api_key
#         }
        
#         # Fetch overview data for fundamentals
#         overview_params = {
#             'function': 'OVERVIEW',
#             'symbol': clean_symbol,
#             'apikey': self.api_key
#         }
        
#         async with aiohttp.ClientSession() as session:
#             try:
#                 # Fetch quote data
#                 logger.debug(f"🌐 {self.name} making quote request for {symbol}")
#                 async with session.get(self.base_url, params=quote_params, timeout=PRICE_REQUEST_TIMEOUT) as resp:
#                     if resp.status == 200:
#                         quote_data = await resp.json()
#                         logger.debug(f"📨 {self.name} received quote response for {symbol}")
                        
#                         if "Note" in quote_data and "API call frequency" in quote_data["Note"]:
#                             logger.warning(f"🚫 {self.name} rate limit message received for {symbol}")
#                             return None
                        
#                         quote = quote_data.get('Global Quote', {})
#                         if not quote:
#                             logger.warning(f"❌ {self.name} no quote data for {symbol}")
#                             return None
                            
#                         price_str = quote.get('05. price', '0')
#                         try:
#                             price = float(price_str)
#                             if price <= 0:
#                                 logger.warning(f"❌ {self.name} invalid price for {symbol}: {price_str}")
#                                 return None
#                             logger.info(f"💰 {self.name} got price for {symbol}: ₹{price}")
#                         except ValueError:
#                             logger.error(f"❌ {self.name} price conversion failed for {symbol}: {price_str}")
#                             return None
#                     else:
#                         logger.error(f"❌ {self.name} HTTP {resp.status} for quote of {symbol}")
#                         return None
                
#                 # Fetch overview data for fundamentals
#                 overview_data = {}
#                 try:
#                     logger.debug(f"🌐 {self.name} making overview request for {symbol}")
#                     async with session.get(self.base_url, params=overview_params, timeout=PRICE_REQUEST_TIMEOUT) as resp:
#                         if resp.status == 200:
#                             overview_data = await resp.json()
#                             logger.debug(f"📨 {self.name} received overview response for {symbol}")
#                             if overview_data.get('Name'):
#                                 logger.info(f"🏢 {self.name} got company data for {symbol}: {overview_data.get('Name')}")
#                 except Exception as e:
#                     logger.warning(f"⚠️ {self.name} overview fetch failed for {symbol}: {str(e)}")
                
#                 # Create EnhancedStockPrice object
#                 stock_price = EnhancedStockPrice(
#                     symbol=symbol,
#                     price=price,
#                     source=self.name,
#                     timestamp=time.time(),
#                     name=overview_data.get('Name'),
#                     exchange=overview_data.get('Exchange'),
#                     high_52w=float(quote.get('03. high', 0)) or None,
#                     low_52w=float(quote.get('04. low', 0)) or None,
#                     market_cap=self._parse_market_cap(overview_data.get('MarketCapitalization')),
#                     pe_ratio=float(overview_data.get('PERatio', 0)) or None,
#                     dividend_yield=float(overview_data.get('DividendYield', 0)) or None,
#                     sector=overview_data.get('Sector')
#                 )
                
#                 logger.info(f"🎯 {self.name} created stock price object for {symbol}")
#                 return stock_price
                        
#             except Exception as e:
#                 logger.error(f"💥 {self.name} exception for {symbol}: {str(e)}")
        
#         return None
    
#     def _parse_market_cap(self, market_cap_str: Optional[str]) -> Optional[float]:
#         if not market_cap_str:
#             return None
        
#         try:
#             if market_cap_str[-1] == 'B':
#                 result = float(market_cap_str[:-1]) * 1_000_000_000
#             elif market_cap_str[-1] == 'M':
#                 result = float(market_cap_str[:-1]) * 1_000_000
#             elif market_cap_str[-1] == 'T':
#                 result = float(market_cap_str[:-1]) * 1_000_000_000_000
#             else:
#                 result = float(market_cap_str)
            
#             logger.debug(f"💰 Market cap parsed: {market_cap_str} -> {result}")
#             return result
#         except ValueError as e:
#             logger.warning(f"❌ Market cap parsing failed: {market_cap_str} - {e}")
#             return None

# class TwelveDataSource:
#     name = "TwelveData"
    
#     def __init__(self):
#         logger.info(f"🔧 Initializing {self.name} source")
#         self.api_key = TWELVE_DATA_API_KEY
#         self.base_url = "https://api.twelvedata.com"
#         logger.info(f"✅ {self.name} source initialized (API key: {'***' if self.api_key and self.api_key != 'demo' else 'NOT SET'})")
    
#     async def fetch_batch(self, symbols: List[str]) -> Dict[str, EnhancedStockPrice]:
#         if not self.api_key or self.api_key == "demo":
#             logger.warning(f"🚫 {self.name} API key not set, skipping")
#             return {}
            
#         logger.info(f"🚀 {self.name} fetching batch of {len(symbols)} symbols")
        
#         # TwelveData supports batch but limit size
#         batch_symbols = symbols[:15]
#         clean_symbols = [s.replace('.NS', '').replace('.BO', '') for s in batch_symbols]
#         logger.debug(f"🔍 {self.name} cleaned symbols: {clean_symbols}")
        
#         params = {
#             'symbol': ','.join(clean_symbols),
#             'apikey': self.api_key
#         }
        
#         async with aiohttp.ClientSession() as session:
#             try:
#                 url = f"{self.base_url}/price"
#                 logger.info(f"🌐 {self.name} making batch request to {url}")
#                 async with session.get(url, params=params, timeout=15) as resp:
#                     if resp.status == 200:
#                         data = await resp.json()
#                         logger.info(f"📨 {self.name} received batch response")
                        
#                         if 'code' in data and data['code'] == 429:
#                             logger.warning(f"🚫 {self.name} rate limited")
#                             return {}
                        
#                         results = {}
#                         for symbol, symbol_data in data.items():
#                             if 'price' in symbol_data and symbol_data['price'] not in [None, '']:
#                                 # Map back to original symbol
#                                 original_symbol = next((s for s in batch_symbols 
#                                                       if s.startswith(symbol.split('.')[0])), 
#                                                       f"{symbol}.NS")
                                
#                                 try:
#                                     price = float(symbol_data['price'])
#                                     results[original_symbol] = EnhancedStockPrice(
#                                         symbol=original_symbol,
#                                         price=price,
#                                         source=self.name,
#                                         timestamp=time.time()
#                                     )
#                                     logger.info(f"✅ {self.name} SUCCESS for {original_symbol}: ₹{price}")
#                                 except ValueError as e:
#                                     logger.error(f"❌ {self.name} price conversion failed for {symbol}: {symbol_data['price']} - {e}")
#                                     continue
                        
#                         logger.info(f"📦 {self.name} batch complete: {len(results)}/{len(batch_symbols)} successful")
#                         return results
#                     else:
#                         logger.error(f"❌ {self.name} HTTP {resp.status} for batch request")
#             except Exception as e:
#                 logger.error(f"💥 {self.name} batch request failed: {str(e)}")
        
#         return {}

# class FinnhubSource:
#     name = "Finnhub"
    
#     def __init__(self):
#         logger.info(f"🔧 Initializing {self.name} source")
#         self.api_key = FINNHUB_API_KEY
#         self.base_url = "https://finnhub.io/api/v1"
#         logger.info(f"✅ {self.name} source initialized (API key: {'***' if self.api_key and self.api_key != 'demo' else 'NOT SET'})")
    
#     async def fetch_batch(self, symbols: List[str]) -> Dict[str, EnhancedStockPrice]:
#         if not self.api_key or self.api_key == "demo":
#             logger.warning(f"🚫 {self.name} API key not set, skipping")
#             return {}
            
#         logger.info(f"🚀 {self.name} fetching batch of {len(symbols)} symbols")
#         results = {}
        
#         # Sequential requests with rate limiting
#         for symbol in symbols[:25]:
#             logger.info(f"🔄 {self.name} processing {symbol}")
#             price_data = await self._fetch_single(symbol)
            
#             if price_data and price_data.price > 0:
#                 results[symbol] = price_data
#                 logger.info(f"✅ {self.name} SUCCESS for {symbol}: ₹{price_data.price}")
#             else:
#                 logger.warning(f"❌ {self.name} FAILED for {symbol}")
            
#             # Rate limit: 60 req/min = 1 req/second
#             logger.info(f"⏳ {self.name} waiting 1.1 seconds for rate limit...")
#             await asyncio.sleep(1.1)
        
#         logger.info(f"📦 {self.name} batch complete: {len(results)}/{len(symbols[:25])} successful")
#         return results
    
#     async def _fetch_single(self, symbol: str) -> Optional[EnhancedStockPrice]:
#         clean_symbol = symbol.replace('.NS', '').replace('.BO', '')
#         logger.debug(f"🔍 {self.name} converting {symbol} -> {clean_symbol}")
        
#         # Fetch quote
#         quote_url = f"{self.base_url}/quote"
#         quote_params = {
#             'symbol': clean_symbol,
#             'token': self.api_key
#         }
        
#         # Fetch company profile
#         profile_url = f"{self.base_url}/stock/profile2"
#         profile_params = {
#             'symbol': clean_symbol,
#             'token': self.api_key
#         }
        
#         async with aiohttp.ClientSession() as session:
#             try:
#                 # Fetch quote
#                 logger.debug(f"🌐 {self.name} making quote request for {symbol}")
#                 async with session.get(quote_url, params=quote_params, timeout=10) as resp:
#                     if resp.status == 200:
#                         quote_data = await resp.json()
#                         current_price = quote_data.get('c', 0)
#                         logger.debug(f"📨 {self.name} received quote response for {symbol}: {current_price}")
                        
#                         if not current_price or current_price <= 0:
#                             logger.warning(f"❌ {self.name} invalid price for {symbol}: {current_price}")
#                             return None
                    
#                 # Fetch profile
#                 profile_data = {}
#                 try:
#                     logger.debug(f"🌐 {self.name} making profile request for {symbol}")
#                     async with session.get(profile_url, params=profile_params, timeout=10) as resp:
#                         if resp.status == 200:
#                             profile_data = await resp.json()
#                             logger.debug(f"📨 {self.name} received profile response for {symbol}")
#                             if profile_data.get('name'):
#                                 logger.info(f"🏢 {self.name} got company data for {symbol}: {profile_data.get('name')}")
#                 except Exception as e:
#                     logger.warning(f"⚠️ {self.name} profile fetch failed for {symbol}: {str(e)}")
                
#                 stock_price = EnhancedStockPrice(
#                     symbol=symbol,
#                     price=float(current_price),
#                     source=self.name,
#                     timestamp=time.time(),
#                     high_52w=quote_data.get('h'),
#                     low_52w=quote_data.get('l'),
#                     name=profile_data.get('name'),
#                     exchange=profile_data.get('exchange'),
#                     market_cap=profile_data.get('marketCapitalization'),
#                     sector=profile_data.get('finnhubIndustry')
#                 )
                
#                 logger.info(f"🎯 {self.name} created stock price object for {symbol}")
#                 return stock_price
                    
#             except Exception as e:
#                 logger.error(f"💥 {self.name} exception for {symbol}: {str(e)}")
        
#         return None

# class YahooFinanceSource:
#     name = "YahooFinance"
    
#     def __init__(self):
#         logger.info(f"🔧 Initializing {self.name} source")
    
#     async def fetch_batch(self, symbols: List[str]) -> Dict[str, EnhancedStockPrice]:
#         logger.info(f"🚀 {self.name} fetching batch of {len(symbols)} symbols")
        
#         # Very small batches with long delays
#         batch_size = 4
#         results = {}
        
#         for i in range(0, len(symbols), batch_size):
#             batch = symbols[i:i + batch_size]
#             logger.info(f"🔄 {self.name} processing batch {i//batch_size + 1}: {batch}")
            
#             batch_results = await self._fetch_small_batch(batch)
#             results.update(batch_results)
#             logger.info(f"📦 {self.name} batch {i//batch_size + 1} complete: {len(batch_results)}/{len(batch)} successful")
            
#             if i + batch_size < len(symbols):
#                 wait_time = random.uniform(8, 12)
#                 logger.info(f"⏳ {self.name} waiting {wait_time:.1f} seconds before next batch...")
#                 await asyncio.sleep(wait_time)
        
#         logger.info(f"🎯 {self.name} all batches complete: {len(results)}/{len(symbols)} total successful")
#         return results
    
#     async def _fetch_small_batch(self, symbols: List[str]) -> Dict[str, EnhancedStockPrice]:
#         url = "https://query1.finance.yahoo.com/v7/finance/quote"
#         params = {"symbols": ",".join(symbols)}
        
#         headers = {
#             "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
#             "Accept": "application/json",
#             "Referer": "https://finance.yahoo.com/"
#         }
        
#         async with aiohttp.ClientSession() as session:
#             try:
#                 logger.info(f"🌐 {self.name} making request for symbols: {symbols}")
#                 async with session.get(url, params=params, headers=headers, timeout=10) as resp:
#                     if resp.status == 200:
#                         data = await resp.json()
#                         logger.info(f"📨 {self.name} received response for {len(symbols)} symbols")
                        
#                         results = {}
#                         for item in data.get("quoteResponse", {}).get("result", []):
#                             symbol = item.get("symbol")
#                             price = item.get("regularMarketPrice")
                            
#                             if price and price > 0:
#                                 stock_price = EnhancedStockPrice(
#                                     symbol=symbol,
#                                     price=float(price),
#                                     source=self.name,
#                                     timestamp=time.time(),
#                                     high_52w=item.get("fiftyTwoWeekHigh"),
#                                     low_52w=item.get("fiftyTwoWeekLow"),
#                                     name=item.get("longName"),
#                                     exchange=item.get("fullExchangeName"),
#                                     market_cap=item.get("marketCap"),
#                                     pe_ratio=item.get("trailingPE"),
#                                     dividend_yield=item.get("dividendYield"),
#                                     sector=item.get("sector")
#                                 )
#                                 results[symbol] = stock_price
#                                 logger.info(f"✅ {self.name} SUCCESS for {symbol}: ₹{price}")
                        
#                         return results
#                     elif resp.status == 429:
#                         logger.warning(f"🚫 {self.name} rate limited (HTTP 429)")
#                     else:
#                         logger.error(f"❌ {self.name} HTTP {resp.status} for batch request")
#             except Exception as e:
#                 logger.error(f"💥 {self.name} batch request failed: {str(e)}")
        
#         return {}

# # Test function
# async def test_fetcher():
#     """Test the fetcher manually"""
#     logger.info("🧪 STARTING MANUAL TEST OF ROBUST PRICE FETCHER")
    
#     from app.database import SessionLocal
#     db = SessionLocal()
    
#     try:
#         fetcher = MultiSourcePriceFetcher(db_session=db)
#         test_symbols = ["RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS"]
        
#         logger.info(f"🎯 Testing with symbols: {test_symbols}")
#         results = await fetcher.fetch_prices(test_symbols)
        
#         logger.info(f"🎉 TEST COMPLETE: {len(results)}/{len(test_symbols)} successful")
        
#         for symbol, data in results.items():
#             logger.info(f"📊 RESULT - {symbol}: ₹{data.price} via {data.source}")
#             if data.name:
#                 logger.info(f"   Company: {data.name}")
#             if data.market_cap:
#                 logger.info(f"   Market Cap: {data.market_cap}")
        
#     except Exception as e:
#         logger.error(f"💥 TEST FAILED: {str(e)}")
#         import traceback
#         logger.error(traceback.format_exc())
#     finally:
#         db.close()

# if __name__ == "__main__":
#     # Run manual test
#     asyncio.run(test_fetcher())

# app/services/robust_price_fetcher.py
import asyncio
import logging
from typing import Dict, List
from app.services.yahoo_finance_source import YahooFinanceSource, StockPrice

logger = logging.getLogger("robust_price_fetcher")

class RobustPriceFetcher:
    """Simplified price fetcher using only YahooFinance"""
    
    def __init__(self):
        logger.info("🔄 Initializing RobustPriceFetcher")
        self.source = YahooFinanceSource()
        logger.info("✅ RobustPriceFetcher initialized with YahooFinance")
    
    async def fetch_prices(self, symbols: List[str]) -> Dict[str, StockPrice]:
        """Fetch prices using YahooFinance"""
        logger.info(f"🎯 Fetching prices for {len(symbols)} symbols: {symbols}")
        
        if not symbols:
            logger.warning("❌ No symbols provided")
            return {}
        
        results = await self.source.fetch_batch(symbols)
        
        # Log summary
        if results:
            logger.info("🎉 PRICE FETCH SUMMARY:")
            for symbol, data in results.items():
                logger.info(f"   ✅ {symbol}: ₹{data.price} (via {data.source})")
        else:
            logger.error("❌ No prices fetched!")
        
        return results