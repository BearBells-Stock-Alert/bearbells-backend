import yfinance as yf
import pandas as pd
import datetime

from app.services.nse_service import NSEService
from app.services.screener_service import ScreenerService


class StockDataService:

    @staticmethod
    def get_basic_info(symbol: str):
        """
        Fetch basic stock info from Yahoo Finance.
        If rate-limited, use NSE fallback service.
        """
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.get_info()  # UPDATED: safer than .info call
        except Exception as e:
            print(f"[Yahoo Error] {symbol}: {e}")
            return StockDataService.get_basic_info_from_nse(symbol)

        return {
            "symbol": symbol,
            "current_price": info.get("currentPrice"),
            "market_cap": info.get("marketCap"),
            "pe_ratio": info.get("trailingPE"),
            "pb_ratio": info.get("priceToBook"),
            "dividend_yield": info.get("dividendYield"),
            "52w_high": info.get("fiftyTwoWeekHigh"),
            "52w_low": info.get("fiftyTwoWeekLow"),
            "sector": info.get("sector"),
            "source": "yfinance"
        }

    @staticmethod
    def get_basic_info_from_nse(symbol: str):
        print(f"[Using NSE Live] {symbol}")
        data = NSEService.get_live_data(symbol)

        if not data:
            print(f"[NSE Fallback STILL] {symbol}")
            return {
                "symbol": symbol,
                "current_price": None,
                "market_cap": None,
                "pe_ratio": None,
                "pb_ratio": None,
                "dividend_yield": None,
                "52w_high": None,
                "52w_low": None,
                "sector": None,
                "source": "nse_failed"
            }

        return data

    @staticmethod
    def get_financials(symbol: str):
        """
        Financial performance metrics from Yahoo Finance
        """
        ticker = yf.Ticker(symbol)

        financials = ticker.financials
        balance_sheet = ticker.balance_sheet

        return {
            "revenue": financials.loc["Total Revenue"].tolist() if "Total Revenue" in financials.index else None,
            "net_income": financials.loc["Net Income"].tolist() if "Net Income" in financials.index else None,
            "total_assets": balance_sheet.loc["Total Assets"].tolist() if "Total Assets" in balance_sheet.index else None,
            "total_liabilities": balance_sheet.loc["Total Liabilities Net Minority Interest"].tolist()
            if "Total Liabilities Net Minority Interest" in balance_sheet.index else None,
        }

    @staticmethod
    def get_price_history(symbol: str, period="6mo"):
        """
        Fetch price history (for RSI, MACD, EMA later)
        """
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period)
        return df


    @staticmethod
    def get_fundamentals(symbol: str):
        print(f"[Fetching Screener fundamentals] {symbol}")
        return ScreenerService.get_fundamentals(symbol)