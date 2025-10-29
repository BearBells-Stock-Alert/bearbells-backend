# app/services/symbol_seeder.py
"""
Download NSE/BSE master lists and upsert Stock rows.
This script tries to fetch from exchange endpoints (uses friendly headers).
If the exchanges block requests, you can download files manually and point to them.
"""
import csv, io, requests
from typing import List

from app.crud.stocks import upsert_stock
from app.database import SessionLocal
from datetime import datetime

# URLs (may change; if blocked, download files manually and use local paths)
NSE_URL = "https://archives.nseindia.com/content/equities/EQUITY_L.csv"
BSE_URL = "https://www.bseindia.com/downloads1/List_of_companies.csv"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; BearBellsBot/1.0; +https://example.com)",
    "Accept": "text/csv,text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Referer": "https://www.nseindia.com/"
}

def download_text(url: str) -> str:
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    return resp.text

def parse_nse(text: str) -> List[dict]:
    rdr = csv.DictReader(io.StringIO(text))
    out = []
    for row in rdr:
        # try multiple header names defensively
        symbol = row.get("SYMBOL") or row.get("Symbol") or row.get("tradingsymbol") or row.get("SC_CODE")
        name = row.get("NAME OF COMPANY") or row.get("NAME OF COMPANY ") or row.get("Company Name") or row.get("NAME")
        if not symbol:
            continue
        symbol = symbol.strip().upper()
        yahoo_symbol = f"{symbol}.NS"
        out.append({"symbol": yahoo_symbol, "name": (name or symbol).strip(), "exchange": "NSE"})
    return out

def parse_bse(text: str) -> List[dict]:
    rdr = csv.DictReader(io.StringIO(text))
    out = []
    for row in rdr:
        # BSE often has 'Scrip code' column numeric
        scrip = None
        for k in row.keys():
            if k.strip().lower().startswith("scrip"):
                scrip = row.get(k)
                break
        name = row.get("Security Name") or row.get("Security Name ") or row.get("Company Name") or row.get("NAME")
        if not scrip:
            continue
        scrip = scrip.strip()
        yahoo_symbol = f"{scrip}.BO"
        out.append({"symbol": yahoo_symbol, "name": (name or yahoo_symbol).strip(), "exchange": "BSE"})
    return out

def seed_all():
    db = SessionLocal()
    total = 0
    try:
        # NSE
        try:
            text = download_text(NSE_URL)
            rows = parse_nse(text)
            print(f"NSE rows parsed: {len(rows)}")
            for r in rows:
                upsert_stock(db, r["symbol"], r["name"], r["exchange"])
            total += len(rows)
        except Exception as e:
            print("Failed to seed NSE:", e)

        # BSE
        try:
            text = download_text(BSE_URL)
            rows = parse_bse(text)
            print(f"BSE rows parsed: {len(rows)}")
            for r in rows:
                upsert_stock(db, r["symbol"], r["name"], r["exchange"])
            total += len(rows)
        except Exception as e:
            print("Failed to seed BSE:", e)

        print("Seeding complete. Total tickers processed:", total)
    finally:
        db.close()

if __name__ == "__main__":
    seed_all()
