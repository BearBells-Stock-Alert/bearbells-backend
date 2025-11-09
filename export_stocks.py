# export_stocks.py
import json
from app.database import SessionLocal
from app.models import Stock

db = SessionLocal()
try:
    stocks = db.query(Stock).all()
    stock_data = []
    for stock in stocks:
        stock_data.append({
            "symbol": stock.symbol,
            "name": stock.name,
            "exchange": stock.exchange,
            "sector": stock.sector
        })
    
    with open("stocks_export.json", "w") as f:
        json.dump(stock_data, f, indent=2)
    
    print(f"✅ Exported {len(stock_data)} stocks to stocks_export.json")
finally:
    db.close()