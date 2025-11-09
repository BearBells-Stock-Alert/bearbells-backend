# test_endpoints.py
import requests

BASE_URL = "https://bearbells-backend.onrender.com"

def test_endpoints():
    endpoints = [
        "/",
        "/health",
        "/docs",
        "/api/stocks/",
        "/stocks/",  # Try without /api prefix
        "/create-tables"
    ]
    
    for endpoint in endpoints:
        try:
            # Test GET first
            response = requests.get(f"{BASE_URL}{endpoint}", timeout=10)
            print(f"🔗 GET {endpoint}: {response.status_code}")
            
            # If GET works, test POST for stocks endpoint
            if endpoint in ["/api/stocks/", "/stocks/"] and response.status_code != 404:
                test_data = {"symbol": "TEST.NS", "name": "Test Stock", "exchange": "NSE"}
                post_response = requests.post(f"{BASE_URL}{endpoint}", json=test_data, timeout=10)
                print(f"📮 POST {endpoint}: {post_response.status_code}")
                
        except Exception as e:
            print(f"❌ {endpoint}: Error - {e}")

if __name__ == "__main__":
    test_endpoints()