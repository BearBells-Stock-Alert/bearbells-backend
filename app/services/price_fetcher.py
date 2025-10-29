# app/services/price_fetcher.py - RATE LIMIT COMPLIANT
import requests, time, logging, random
from app.config import PRICE_RETRIES, PRICE_REQUEST_TIMEOUT, PRICE_BACKOFF_BASE
from typing import List, Dict, Any

logger = logging.getLogger("price_fetcher")

# Yahoo Finance endpoint
YAHOO_QUOTE_URL = "https://query1.finance.yahoo.com/v7/finance/quote"

# Realistic browser headers rotation
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0"
]

def get_rotated_headers():
    """Return realistic browser headers"""
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "application/json,text/javascript,*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Referer": "https://finance.yahoo.com/",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-site"
    }

def fetch_quotes_batch(symbols: List[str]) -> Dict[str, Dict[str, Any]]:
    """
    Yahoo-compliant batch fetcher with proper rate limiting
    """
    if not symbols:
        return {}
    
    # Shuffle symbols to avoid predictable patterns
    shuffled_symbols = symbols.copy()
    random.shuffle(shuffled_symbols)
    
    params = {"symbols": ",".join(shuffled_symbols)}
    attempt = 0
    
    logger.info(f"Fetching batch of {len(symbols)} symbols")
    
    while attempt < PRICE_RETRIES:
        attempt += 1
        
        try:
            # Add random delay to avoid synchronized requests
            time.sleep(random.uniform(0.5, 1.5))
            
            headers = get_rotated_headers()
            
            resp = requests.get(
                YAHOO_QUOTE_URL, 
                params=params, 
                headers=headers, 
                timeout=PRICE_REQUEST_TIMEOUT
            )
            
            if resp.status_code == 200:
                j = resp.json()
                results = j.get("quoteResponse", {}).get("result", [])
                out = {}
                
                for item in results:
                    sym = item.get("symbol")
                    price = item.get("regularMarketPrice")
                    
                    # Fallback pricing
                    if price is None:
                        price = item.get("ask") or item.get("bid") or item.get("previousClose")
                    
                    out[sym] = {
                        "price": _safe_float(price),
                        "fiftyTwoWeekHigh": _safe_float(item.get("fiftyTwoWeekHigh")),
                        "fiftyTwoWeekLow": _safe_float(item.get("fiftyTwoWeekLow"))
                    }
                
                success_rate = len(out) / len(symbols) * 100
                logger.info(f"Batch success: {len(out)}/{len(symbols)} symbols ({success_rate:.1f}%)")
                return out
                
            elif resp.status_code == 429:
                # Rate limited - wait significantly longer
                wait_time = (PRICE_BACKOFF_BASE ** attempt) + random.uniform(5, 10)
                logger.warning(f"Rate limited (429). Waiting {wait_time:.1f}s before retry {attempt}")
                time.sleep(wait_time)
                continue
                
            else:
                logger.warning(f"Yahoo returned HTTP {resp.status_code} on attempt {attempt}")
                if resp.status_code >= 500:
                    # Server error - wait longer
                    wait_time = (PRICE_BACKOFF_BASE ** attempt) + random.uniform(3, 7)
                else:
                    wait_time = PRICE_BACKOFF_BASE ** attempt
                
                time.sleep(wait_time)
                
        except requests.exceptions.Timeout:
            logger.warning(f"Request timeout on attempt {attempt}")
        except requests.exceptions.ConnectionError:
            logger.warning(f"Connection error on attempt {attempt}")
        except Exception as e:
            logger.warning(f"Unexpected error on attempt {attempt}: {str(e)}")
        
        # Exponential backoff with jitter
        wait_time = (PRICE_BACKOFF_BASE ** attempt) + random.uniform(1, 3)
        time.sleep(wait_time)
    
    logger.error(f"Failed to fetch batch after {PRICE_RETRIES} attempts")
    return {}

def _safe_float(x):
    """Safely convert to float"""
    if x is None:
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None