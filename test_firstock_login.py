# test_firstock_login.py
import os
import pyotp
from dotenv import load_dotenv
from thefirstock import thefirstock
import logging

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_login():
    # Get credentials from .env
    user_id = os.getenv("FIRSTOCK_USER_ID")
    password = os.getenv("FIRSTOCK_PASSWORD")  # Your plain text password
    api_key = os.getenv("FIRSTOCK_API_KEY")
    vendor_code = os.getenv("FIRSTOCK_VENDOR_CODE")
    totp_secret = os.getenv("FIRSTOCK_TOTP_SECRET")

    # Generate the live TOTP
    totp_value = ""
    if totp_secret:
        totp = pyotp.TOTP(totp_secret)
        totp_value = totp.now()  # This is the 6-digit code for login [citation:11]
        logger.info(f"✅ Generated TOTP: {totp_value}")

    logger.info("📤 Sending login request...")
    
    # Call login with the live TOTP value
    result = thefirstock.firstock_login(
        userId=user_id,
        password=password,  # Plain text, SDK will hash it [citation:5]
        TOTP=totp_value,    # The current 6-digit code [citation:2]
        vendorCode=vendor_code,
        apiKey=api_key
    )

    logger.info(f"📥 Login result: {result}")

    if result is None:
        # This 'None' issue has been reported in the community [citation:4][citation:9]
        logger.error("❌ Login returned None. This can happen if the SDK swallows an exception. Check your credentials.")
    elif result.get("status") == "success":
        logger.info("✅ Login successful!")
    else:
        logger.error(f"❌ Login failed: {result.get('message', 'Unknown error')}")

if __name__ == "__main__":
    test_login()