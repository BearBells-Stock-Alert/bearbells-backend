# test_get_jkey.py
"""
Test script to get jKey from Firstock using credentials from .env
"""

import os
import hashlib
import pyotp
import requests
import json
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def get_jkey():
    """Get jKey from Firstock using credentials from .env"""
    
    # Get credentials from .env
    user_id = os.getenv("FIRSTOCK_USER_ID")
    password = os.getenv("FIRSTOCK_PASSWORD")
    api_key = os.getenv("FIRSTOCK_API_KEY")
    vendor_code = os.getenv("FIRSTOCK_VENDOR_CODE")
    totp_secret = os.getenv("FIRSTOCK_TOTP_SECRET")
    
    print("=" * 60)
    print("🔑 FETCHING JKEY FROM FIRSTOCK")
    print("=" * 60)
    
    # Check if all required credentials are present
    if not all([user_id, password, api_key, vendor_code]):
        print("❌ Missing required credentials in .env")
        print("Required: FIRSTOCK_USER_ID, FIRSTOCK_PASSWORD, FIRSTOCK_API_KEY, FIRSTOCK_VENDOR_CODE")
        return None
    
    print(f"✅ User ID: {user_id}")
    print(f"✅ API Key: {api_key[:10]}...")
    print(f"✅ Vendor Code: {vendor_code[:10]}...")
    print(f"✅ TOTP Secret: {'SET' if totp_secret else 'NOT SET'}")
    
    # Hash the password (SHA256)
    hashed_password = hashlib.sha256(password.encode()).hexdigest()
    print(f"✅ Hashed password: {hashed_password[:20]}...")
    
    # Generate TOTP
    totp_value = ""
    if totp_secret:
        totp = pyotp.TOTP(totp_secret)
        totp_value = totp.now()
        print(f"✅ Generated TOTP: {totp_value}")
    else:
        print("⚠️ No TOTP secret found (skipping TOTP)")
    
    # Prepare payload
    payload = {
        "userId": user_id,
        "password": hashed_password,
        "vendorCode": vendor_code,
        "apiKey": api_key
    }
    
    if totp_value:
        payload["TOTP"] = totp_value
    
    print("\n📤 Sending login request...")
    
    try:
        # Try V1 endpoint first
        url = "https://api.firstock.in/V1/login"
        print(f"📤 Endpoint: {url}")
        
        response = requests.post(url, json=payload, timeout=30)
        
        print(f"📥 Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"📥 Response: {json.dumps(data, indent=2)}")
            
            if data.get("status") == "success":
                susertoken = data.get("data", {}).get("susertoken")
                if susertoken:
                    print("\n" + "=" * 60)
                    print("✅ LOGIN SUCCESSFUL!")
                    print("=" * 60)
                    print(f"🔑 Your jKey (susertoken):")
                    print(f"{susertoken}")
                    print("=" * 60)
                    print("\n💡 Save this jKey for your REST API calls")
                    print("   Use it in the 'jKey' field of your requests")
                    return susertoken
                else:
                    print("❌ No susertoken found in response")
                    return None
            else:
                print(f"❌ Login failed: {data.get('message', 'Unknown error')}")
                return None
        else:
            print(f"❌ HTTP Error: {response.status_code}")
            print(f"Response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Request failed: {e}")
        return None

if __name__ == "__main__":
    jkey = get_jkey()
    if jkey:
        print("\n✅ Successfully retrieved jKey!")
        print(f"jKey: {jkey}")
    else:
        print("\n❌ Failed to retrieve jKey")
        print("Please check your credentials in .env")