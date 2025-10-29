# app/test_alert_system.py
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal, engine
from app.services.notification_service import (
    GmailService, 
    TelegramService, 
    AlertDispatcher,
    check_and_trigger_alerts
)
from app.config import settings
from app import models
import asyncio

def test_configuration():
    """Test if all required configurations are set"""
    print("🔧 Testing Configuration...")
    
    config_checks = {
        "GMAIL_SENDER_EMAIL": settings.GMAIL_SENDER_EMAIL,
        "GMAIL_SENDER_PASSWORD": "***" if settings.GMAIL_SENDER_PASSWORD else None,
        "TELEGRAM_BOT_TOKEN": "***" if settings.TELEGRAM_BOT_TOKEN else None,
        "DATABASE_URL": settings.DATABASE_URL
    }
    
    all_good = True
    for key, value in config_checks.items():
        status = "✅" if value else "❌"
        print(f"  {status} {key}: {'Set' if value else 'MISSING'}")
        if not value:
            all_good = False
    
    return all_good

def test_gmail_service():
    """Test Gmail service directly"""
    print("\n📧 Testing Gmail Service...")
    
    gmail = GmailService()
    
    try:
        # Test email sending
        test_subject = "🧪 BearBells - Email Service Test"
        test_body = """
        <html>
            <body style="font-family: Arial, sans-serif;">
                <h2 style="color: #2c3e50;">✅ BearBells Email Test</h2>
                <p>This is a test email to verify that the BearBells notification system is working correctly.</p>
                <p>If you're receiving this, email alerts are properly configured!</p>
                <div style="background-color: #ecf0f1; padding: 15px; border-radius: 5px; margin: 20px 0;">
                    <p><strong>Service:</strong> Gmail SMTP</p>
                    <p><strong>Status:</strong> Operational</p>
                    <p><strong>Time:</strong> Test completed successfully</p>
                </div>
            </body>
        </html>
        """
        
        # Replace with your test email
        test_email = "your_test_email@example.com"  # CHANGE THIS
        
        success = gmail.send_alert_email(test_email, test_subject, test_body)
        
        if success:
            print("✅ Gmail service test: SUCCESS")
            return True
        else:
            print("❌ Gmail service test: FAILED")
            return False
            
    except Exception as e:
        print(f"❌ Gmail service error: {e}")
        return False

def test_telegram_service():
    """Test Telegram service directly"""
    print("\n📱 Testing Telegram Service...")
    
    telegram = TelegramService()
    
    try:
        # Use your chat_id from earlier tests
        test_chat_id = "904535221"  # Your chat_id
        
        test_message = """
*🧪 BearBells - Telegram Service Test*

This is a test message to verify that the Telegram notification system is working correctly.

✅ If you're receiving this, Telegram alerts are properly configured!

• Service: Telegram Bot API
• Status: Operational  
• Time: Test completed successfully

You'll receive real stock alerts here when your price targets are hit!
        """.strip()
        
        success = telegram.send_alert_message(test_chat_id, test_message)
        
        if success:
            print("✅ Telegram service test: SUCCESS")
            return True
        else:
            print("❌ Telegram service test: FAILED")
            return False
            
    except Exception as e:
        print(f"❌ Telegram service error: {e}")
        return False

def test_alert_dispatcher():
    """Test the complete alert dispatcher with database"""
    print("\n🚨 Testing Alert Dispatcher...")
    
    db = SessionLocal()
    try:
        # Get a test user with email and Telegram
        user = db.query(models.User).filter(
            models.User.email.isnot(None)
        ).first()
        
        if not user:
            print("❌ No users with email found in database")
            return False
        
        print(f"👤 Testing with user: {user.email}")
        
        # Get or create a test stock
        stock = db.query(models.Stock).first()
        if not stock:
            stock = models.Stock(
                symbol="TEST",
                name="Test Stock",
                exchange="NSE",
                last_price=150.0
            )
            db.add(stock)
            db.commit()
            db.refresh(stock)
        
        # Create a test alert
        test_alert = models.Alert(
            user_id=user.id,
            stock_id=stock.id,
            alert_type="target",
            threshold=100.0,
            comparison="gte",
            enabled=True
        )
        db.add(test_alert)
        db.commit()
        db.refresh(test_alert)
        
        print(f"📊 Created test alert for {stock.symbol} at ₹{test_alert.threshold}")
        
        # Test the dispatcher
        dispatcher = AlertDispatcher(db)
        
        # Trigger with a price above threshold
        test_price = 105.0
        success = dispatcher.trigger_alert(test_alert, stock, test_price)
        
        if success:
            print("✅ Alert dispatcher test: SUCCESS")
        else:
            print("❌ Alert dispatcher test: FAILED - Check logs for details")
        
        # Clean up
        db.delete(test_alert)
        db.commit()
        
        return success
        
    except Exception as e:
        print(f"❌ Alert dispatcher error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()

def test_manual_alert_trigger():
    """Test the manual alert trigger endpoint functionality"""
    print("\n🔔 Testing Manual Alert Trigger...")
    
    db = SessionLocal()
    try:
        # This simulates what happens when you call the /alerts/check-all endpoint
        stats = check_and_trigger_alerts(db)
        
        print(f"📊 Alert check results:")
        print(f"  • Alerts checked: {stats['checked']}")
        print(f"  • Alerts triggered: {stats['triggered']}")
        print(f"  • Errors: {stats['errors']}")
        
        if stats['errors'] == 0:
            print("✅ Manual alert trigger test: SUCCESS")
            return True
        else:
            print("⚠️ Manual alert trigger test: COMPLETED WITH ERRORS")
            return False
            
    except Exception as e:
        print(f"❌ Manual alert trigger error: {e}")
        return False
    finally:
        db.close()

def run_comprehensive_test():
    """Run all tests"""
    print("🧪 Starting Comprehensive Alert System Test...")
    print("=" * 50)
    
    results = {}
    
    # Test 1: Configuration
    results['config'] = test_configuration()
    
    if results['config']:
        # Test 2: Gmail Service
        results['gmail'] = test_gmail_service()
        
        # Test 3: Telegram Service  
        results['telegram'] = test_telegram_service()
        
        # Test 4: Alert Dispatcher
        results['dispatcher'] = test_alert_dispatcher()
        
        # Test 5: Manual Trigger
        results['manual'] = test_manual_alert_trigger()
    
    # Summary
    print("\n" + "=" * 50)
    print("📋 TEST SUMMARY")
    print("=" * 50)
    
    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} {test_name.upper()}")
    
    all_passed = all(results.values())
    
    if all_passed:
        print("\n🎉 ALL TESTS PASSED! Your alert system is working correctly.")
    else:
        print("\n⚠️ SOME TESTS FAILED. Check the logs above for issues.")
    
    return all_passed

if __name__ == "__main__":
    run_comprehensive_test()