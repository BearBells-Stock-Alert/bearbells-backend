# app/services/market_hours.py
import datetime
from typing import Dict, Any

class MarketHours:
    """Indian Stock Market Hours Utility"""
    
    @staticmethod
    def is_market_open() -> bool:
        """Check if market is currently open (9:15 AM - 3:30 PM IST, Mon-Fri)"""
        # Use timezone-aware UTC datetime
        utc_now = datetime.datetime.now(datetime.timezone.utc)
        # Convert to IST (UTC+5:30)
        ist_offset = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
        now = utc_now.astimezone(ist_offset)
        
        # Check weekend
        if now.weekday() >= 5:  # Saturday (5) or Sunday (6)
            return False
        
        # Check time
        market_open = now.replace(hour=9, minute=15, second=0, microsecond=0, tzinfo=ist_offset)
        market_close = now.replace(hour=15, minute=30, second=0, microsecond=0, tzinfo=ist_offset)
        
        return market_open <= now <= market_close
    
    @staticmethod
    def get_current_interval() -> str:
        """Get current market phase"""
        # Use timezone-aware UTC datetime
        utc_now = datetime.datetime.now(datetime.timezone.utc)
        # Convert to IST (UTC+5:30)
        ist_offset = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
        now = utc_now.astimezone(ist_offset)
        
        if now.weekday() >= 5:
            return "weekend"
        
        market_open = now.replace(hour=9, minute=15, second=0, microsecond=0, tzinfo=ist_offset)
        market_close = now.replace(hour=15, minute=30, second=0, microsecond=0, tzinfo=ist_offset)
        pre_market_end = now.replace(hour=9, minute=14, second=59, microsecond=0, tzinfo=ist_offset)
        post_market_start = now.replace(hour=15, minute=30, second=1, microsecond=0, tzinfo=ist_offset)
        
        if market_open <= now <= market_close:
            return "market_open"
        elif now < market_open and now > pre_market_end:
            return "pre_market"
        elif now > market_close and now < post_market_start:
            return "post_market"
        else:
            return "market_closed"
    
    @staticmethod
    def get_update_interval() -> int:
        """Get appropriate update interval based on market phase"""
        from app.config import (
            PRICE_INTERVAL_MARKET_OPEN, PRICE_INTERVAL_PRE_POST,
            PRICE_INTERVAL_MARKET_CLOSED, PRICE_INTERVAL_WEEKEND
        )
        
        phase = MarketHours.get_current_interval()
        
        return {
            "market_open": PRICE_INTERVAL_MARKET_OPEN,
            "pre_market": PRICE_INTERVAL_PRE_POST,
            "post_market": PRICE_INTERVAL_PRE_POST,
            "market_closed": PRICE_INTERVAL_MARKET_CLOSED,
            "weekend": PRICE_INTERVAL_WEEKEND
        }[phase]
    
    @staticmethod
    def should_update_all_stocks() -> bool:
        """During market hours, update all stocks; otherwise only priority ones"""
        return MarketHours.get_current_interval() == "market_open"