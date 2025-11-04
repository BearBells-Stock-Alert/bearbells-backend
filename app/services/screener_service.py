import requests
import re
from bs4 import BeautifulSoup

class ScreenerService:

    # ✅ Local map fallback for NSE symbols → Screener slugs
    symbol_map = {
        "TCS.NS": "tcs",
        "HDFCBANK.NS": "hdfc-bank",
        "RELIANCE.NS": "reliance",
        "INFY.NS": "infosys",
        "ICICIBANK.NS": "icici-bank",
        "KOTAKBANK.NS": "kotak-mahindra-bank",
        "SBIN.NS": "state-bank-of-india",
        "HINDUNILVR.NS": "hindustan-unilever",
        "ITC.NS": "itc",
        "LT.NS": "larsen-toubro",
    }

    @staticmethod
    def your_search_scrape_fallback(company: str):
        search_url = f"https://www.screener.in/search/?q={company}"

        try:
            res = requests.get(search_url, headers={"User-Agent": "Mozilla/5.0"})
            soup = BeautifulSoup(res.text, "html.parser")

            # ✅ Try consolidated first
            result = soup.select_one("a[href*='/company/'][href*='/consolidated/']")
            if result:
                return "https://www.screener.in" + result["href"]

            # ✅ Normal company page fallback
            result = soup.select_one("a[href*='/company/']")
            if result:
                return "https://www.screener.in" + result["href"]

        except Exception as e:
            print(f"[Scrape fallback error] {company}: {e}")

        return None

    @staticmethod
    def resolve_company_url(symbol: str):
        company = symbol.replace(".NS", "").replace(".BSE", "").upper()

        special_cases = {
            "M&M": "https://www.screener.in/company/M%26M/",
        }

        # Special case fallback
        if company in special_cases:
            return special_cases[company]

        # Direct URL try
        direct_url = f"https://www.screener.in/company/{company}/"
        res = requests.get(direct_url, headers={"User-Agent": "Mozilla/5.0"})

        if res.status_code == 200 and "Page not found" not in res.text:
            return direct_url

        # ✅ Fallback to search scrape
        return ScreenerService.your_search_scrape_fallback(company)

    @staticmethod
    def get_fundamentals(symbol: str):
        url = ScreenerService.resolve_company_url(symbol)

        if not url:
            return {"error": "Company not found", "source": "screener"}

        try:
            res = requests.get(url, headers={"User-Agent": "Mozilla/5.0"})
            soup = BeautifulSoup(res.text, "html.parser")

            def extract(label):
                span = soup.find("span", string=re.compile(label, re.IGNORECASE))
                if span:
                    val = span.find_next("span")
                    return val.text.strip()
                return None

            return {
                "roe": extract("ROE"),
                "roce": extract("ROCE"),
                "debt_to_equity": extract("Debt to equity"),
                "promoter_holding": extract("Promoter holding"),
                "fii_holding": extract("FII holding"),
                "dii_holding": extract("DII holding"),
                "url": url,
                "source": "screener",
            }

        except Exception as e:
            return {"error": f"Scrape failed - {str(e)}", "source": "screener_failed"}
