# test_quote_api.py
import asyncio
import aiohttp
import json

async def test_quote_api():
    """Test YahooFinance Quote API with Indian stocks"""
    
    # Test with different batch sizes
    test_batches = [
        ["RELIANCE.NS", "TCS.NS", "INFY.NS"],  # Small batch
        ["RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "HINDUNILVR.NS", "ITC.NS", "SBIN.NS", "ICICIBANK.NS"],  # 8 symbols
        ["RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "HINDUNILVR.NS", "ITC.NS", "SBIN.NS", "ICICIBANK.NS", "AXISBANK.NS", "KOTAKBANK.NS"]  # 10 symbols
    ]
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
    }
    
    print("🧪 TESTING YAHOOFINANCE QUOTE API")
    print("=" * 50)
    
    for i, symbols in enumerate(test_batches, 1):
        print(f"\n📦 Batch {i}: {len(symbols)} symbols")
        print(f"   Symbols: {symbols}")
        
        url = "https://query1.finance.yahoo.com/v7/finance/quote"
        params = {"symbols": ",".join(symbols)}
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers, timeout=15) as resp:
                    print(f"   📡 HTTP Status: {resp.status}")
                    
                    if resp.status == 200:
                        data = await resp.json()
                        results = data.get("quoteResponse", {})
                        
                        print(f"   📊 Results: {results.get('result', [])}")
                        
                        if "error" in results:
                            print(f"   ❌ Error: {results['error']}")
                        else:
                            quotes = results.get("result", [])
                            print(f"   ✅ Received {len(quotes)} quotes")
                            
                            for quote in quotes:
                                symbol = quote.get("symbol", "Unknown")
                                price = quote.get("regularMarketPrice", "N/A")
                                name = quote.get("longName", "N/A")
                                print(f"      📈 {symbol}: ₹{price} - {name[:30]}...")
                    
                    elif resp.status == 401:
                        print("   🔐 401 Unauthorized")
                    elif resp.status == 429:
                        print("   🚫 429 Rate Limited")
                    else:
                        print(f"   ❌ HTTP {resp.status}")
                        
        except Exception as e:
            print(f"   💥 Exception: {e}")
        
        # Delay between batches
        if i < len(test_batches):
            await asyncio.sleep(2)

async def test_large_batch():
    """Test with a larger batch to find limits"""
    print("\n" + "="*50)
    print("🧪 TESTING LARGE BATCH LIMITS")
    
    # Create a batch of 15 popular Indian stocks
    large_batch = [
        "RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "HINDUNILVR.NS",
        "ITC.NS", "SBIN.NS", "ICICIBANK.NS", "AXISBANK.NS", "KOTAKBANK.NS", 
        "BHARTIARTL.NS", "LT.NS", "ASIANPAINT.NS", "HCLTECH.NS", "MARUTI.NS"
    ]
    
    url = "https://query1.finance.yahoo.com/v7/finance/quote"
    params = {"symbols": ",".join(large_batch)}
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
    }
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=15) as resp:
                print(f"📡 Large Batch ({len(large_batch)} symbols): HTTP {resp.status}")
                
                if resp.status == 200:
                    data = await resp.json()
                    results = data.get("quoteResponse", {})
                    quotes = results.get("result", [])
                    print(f"✅ Received {len(quotes)} out of {len(large_batch)} quotes")
                    
                    # Show first 3 results
                    for quote in quotes[:3]:
                        symbol = quote.get("symbol", "Unknown")
                        price = quote.get("regularMarketPrice", "N/A")
                        print(f"   📈 {symbol}: ₹{price}")
                        
                else:
                    print(f"❌ Failed: HTTP {resp.status}")
                    
    except Exception as e:
        print(f"💥 Exception: {e}")

if __name__ == "__main__":
    print("🚀 Starting YahooFinance Quote API Tests...")
    asyncio.run(test_quote_api())
    asyncio.run(test_large_batch())