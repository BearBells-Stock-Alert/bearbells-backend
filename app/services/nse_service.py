import requests

class NSEService:
    BASE_URL = "https://www.nseindia.com/api/quote-equity"

    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "*/*",
        "Connection": "keep-alive",
        "Referer": "https://www.nseindia.com/"
    }

    @staticmethod
    def get_live_data(symbol: str):
        """
        Fetch live stock data from NSE. Works only for NSE tickers without .NS suffix.
        Example input: TCS.NS --> TCS
        """
        clean_symbol = symbol.replace(".NS", "")

        try:
            url = f"{NSEService.BASE_URL}?symbol={clean_symbol}"
            response = requests.get(url, headers=NSEService.headers)
            data = response.json()

            price_info = data.get("priceInfo", {})
            meta = data.get("metadata", {})

            return {
                "symbol": symbol,
                "current_price": price_info.get("lastPrice"),
                "day_high": price_info.get("intraDayHighLow", {}).get("max", None),
                "day_low": price_info.get("intraDayHighLow", {}).get("min", None),
                "52w_high": price_info.get("weekHighLow", {}).get("max", None),
                "52w_low": price_info.get("weekHighLow", {}).get("min", None),
                "industry": meta.get("industry", None),
                "source": "nse_live"
            }

        except Exception as e:
            print(f"[NSE Error] {symbol}: {e}")
            return None
