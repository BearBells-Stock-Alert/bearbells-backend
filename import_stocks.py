# import_stocks_small.py
import json
import requests
import time

def import_stocks_small_batch():
    # Load exported data
    try:
        with open("stocks_export.json", "r", encoding="utf-8") as f:
            stocks = json.load(f)
    except FileNotFoundError:
        print("❌ stocks_export.json not found. Run export_stocks.py first.")
        return

    BASE_URL = "https://bearbells-backend.onrender.com"
    success_count = 0
    
    print(f"📦 Importing first 50 stocks to test...")
    
    # Only import first 50 stocks to test
    test_stocks = stocks[:50]
    
    for i, stock in enumerate(test_stocks):
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # Clean the data - remove None values
                clean_stock = {k: v for k, v in stock.items() if v is not None}
                
                response = requests.post(f"{BASE_URL}/api/stocks/", json=clean_stock, timeout=30)
                
                if response.status_code == 200:
                    success_count += 1
                    print(f"✅ [{i+1}/{len(test_stocks)}] Added {stock['symbol']}")
                    break  # Success, move to next stock
                else:
                    print(f"⚠️  [{i+1}/{len(test_stocks)}] Attempt {attempt+1} failed {stock['symbol']}: {response.status_code}")
                    if attempt < max_retries - 1:
                        time.sleep(2)  # Wait before retry
                    
            except requests.exceptions.Timeout:
                print(f"⏰ [{i+1}/{len(test_stocks)}] Timeout for {stock['symbol']}, attempt {attempt+1}")
                if attempt < max_retries - 1:
                    time.sleep(2)
            except Exception as e:
                print(f"❌ [{i+1}/{len(test_stocks)}] Error with {stock['symbol']}: {e}")
                break
        
        # Longer delay between stocks to avoid overwhelming
        time.sleep(0.5)
    
    print(f"🎉 Test import completed: {success_count}/{len(test_stocks)} stocks imported successfully")
    if success_count > 0:
        print("✅ Backend is working! You can now import the rest.")
    else:
        print("❌ Backend issues detected. Check Render logs.")

if __name__ == "__main__":
    import_stocks_small_batch()