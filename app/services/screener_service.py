import requests
import re
from bs4 import BeautifulSoup
from typing import List, Dict, Optional
import os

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

    @staticmethod
    def get_document_links_from_page(symbol: str) -> List[Dict[str, str]]:
        """
        Fetches the 'Documents' section from a Screener.in company page
        and returns a list of document titles and their download URLs.
        """
        # Resolve the company URL (uses your existing method)
        page_url = ScreenerService.resolve_company_url(symbol)
        if not page_url:
            print(f"[Screener] Could not resolve URL for symbol: {symbol}")
            return []

        # Ensure we are on the consolidated page to access documents
        if "/consolidated/" not in page_url:
            base_url = page_url.rstrip('/')
            page_url = f"{base_url}/consolidated/#documents"

        try:
            print(f"[Screener] Fetching documents from: {page_url}")
            response = requests.get(page_url, headers={"User-Agent": "Mozilla/5.0"})
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")

            # Find the section containing documents
            # The target is: <h2>Documents</h2> followed by the document list
            documents_section = soup.find('h2', string='Documents')
            if not documents_section:
                print("[Screener] 'Documents' section not found on the page.")
                return []

            # The document links are usually in a <div> following the <h2>
            # or within a <ul> tag. We'll find all <a> tags in the parent container.
            doc_container = documents_section.find_next('div')
            if not doc_container:
                # Fallback: look for a sibling <ul> or <div>
                doc_container = documents_section.find_next_sibling()

            documents = []
            if doc_container:
                # Find all links within this container
                for link in doc_container.find_all('a', href=True):
                    href = link['href']
                    title = link.get_text(strip=True)

                    # Filter for relevant document links (PDFs or other downloadable files)
                    # Screener.in links often start with '/company/...' or are absolute URLs.
                    if href.startswith('/company/') or href.startswith('https://www.screener.in/company/'):
                        if not href.startswith('http'):
                            full_url = f"https://www.screener.in{href}"
                        else:
                            full_url = href

                        # Exclude links that are not documents (e.g., anchor links)
                        if '#' in full_url and not full_url.endswith('.pdf'):
                            continue

                        documents.append({
                            "title": title,
                            "url": full_url
                        })
            
            print(f"[Screener] Found {len(documents)} documents for {symbol}.")
            return documents

        except requests.exceptions.RequestException as e:
            print(f"[Screener] Network error fetching documents: {e}")
            return []
        except Exception as e:
            print(f"[Screener] Unexpected error: {e}")
            return []

    @staticmethod
    def download_document(url: str, save_path: Optional[str] = None) -> Optional[bytes]:
        """
        Downloads a document (PDF, PPT, etc.) from a given URL.
        If save_path is provided, saves the file to disk and returns None.
        Otherwise, returns the raw bytes of the file.
        """
        try:
            print(f"[Screener] Downloading: {url}")
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            response = requests.get(url, headers=headers, stream=True, timeout=30)
            response.raise_for_status()

            if save_path:
                # Ensure the directory exists
                os.makedirs(os.path.dirname(save_path), exist_ok=True)
                with open(save_path, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)
                print(f"[Screener] Document saved to: {save_path}")
                return None
            else:
                return response.content

        except requests.exceptions.RequestException as e:
            print(f"[Screener] Download error for {url}: {e}")
            return None
        except Exception as e:
            print(f"[Screener] Unexpected download error: {e}")
            return None

