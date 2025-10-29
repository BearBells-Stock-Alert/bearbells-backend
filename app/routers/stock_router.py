# app/routers/stock_router.py - FIXED VERSION
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List
from sqlalchemy.orm import Session
from app.database import get_db
from app import schemas
from app.crud.stocks import get_stock_by_symbol, search_stocks
from app.cache import get_cached_price, cache_price, get_cached_metadata
from app import cache as cache_module
from app import models  # ADD THIS IMPORT

router = APIRouter(prefix="/stocks", tags=["Stocks"])

@router.get("/", response_model=List[schemas.StockOut])
async def list_stocks(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):  # ADD async
    """Return paginated stocks with cached prices."""
    # Fix the query - your original query was incorrect
    stocks = db.query(models.Stock).offset(skip).limit(limit).all()
    
    # Try to attach cached prices if available
    out = []
    for stock in stocks:
        # AWAIT the async function
        price, ts = await get_cached_price(stock.symbol)
        if price is not None:
            stock.last_price = price
        out.append(stock)
    return out

@router.get("/search", response_model=List[schemas.StockOut])
async def search(query: str = Query(..., min_length=1), db: Session = Depends(get_db), limit: int = 50):  # ADD async
    stocks = search_stocks(db, query, limit=limit)
    # attach cached price if any
    for stock in stocks:
        # AWAIT the async function
        price, ts = await get_cached_price(stock.symbol)
        if price is not None:
            stock.last_price = price
    return stocks

@router.get("/{symbol}", response_model=schemas.StockOut)
async def get_stock(symbol: str, db: Session = Depends(get_db)):  # ADD async
    symbol = symbol.upper()
    
    # 1) Try metadata cache
    meta = await get_cached_metadata(symbol)  # AWAIT this too
    if meta:
        from datetime import datetime
        return {
            "id": meta.get("id"),
            "symbol": meta.get("symbol"),
            "name": meta.get("name"),
            "exchange": meta.get("exchange"),
            "last_price": meta.get("last_price"),
            "last_price_at": datetime.utcfromtimestamp(meta.get("last_price_at")) if meta.get("last_price_at") else None,
            "fifty_two_week_high": meta.get("fifty_two_week_high"),
            "fifty_two_week_low": meta.get("fifty_two_week_low"),
            "created_at": meta.get("created_at")
        }

    # 2) DB fallback
    stock = get_stock_by_symbol(db, symbol)
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")

    # try attach cached last_price (fast)
    price, ts = await cache_module.get_cached_price(symbol)  # AWAIT this
    if price is not None:
        stock.last_price = price

    # update metadata cache for future
    meta_data = {
        "id": stock.id,
        "symbol": stock.symbol,
        "name": stock.name,
        "exchange": stock.exchange,
        "last_price": stock.last_price,
        "last_price_at": int(stock.last_price_at.timestamp()) if stock.last_price_at else None,
        "fifty_two_week_high": stock.fifty_two_week_high,
        "fifty_two_week_low": stock.fifty_two_week_low,
        "created_at": stock.created_at.isoformat() if stock.created_at else None
    }
    await cache_module.cache_metadata(stock.symbol, meta_data, ttl=180)  # AWAIT this

    return stock