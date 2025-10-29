# app/crud/stock.py
"""
Database CRUD (Create, Read, Update, Delete) operations for stocks.
This module contains all database interactions related to stocks.
"""
from sqlalchemy.orm import Session  # Database session type
from typing import List, Dict, Optional  # Type hints for better code documentation
from app import models  # SQLAlchemy model definitions
from datetime import datetime  # For timestamp handling

def upsert_stock(db: Session, symbol: str, name: str = None, exchange: str = None) -> models.Stock:
    """
    Insert a new stock if it doesn't exist, or update existing stock metadata.
    This is an 'upsert' operation (UPDATE or INSERT).
    
    Args:
        db (Session): SQLAlchemy database session
        symbol (str): Stock symbol (e.g., 'RELIANCE.NS', 'TCS.NS')
        name (str, optional): Company name
        exchange (str, optional): Exchange name (e.g., 'NSE', 'BSE')
    
    Returns:
        models.Stock: The created or updated Stock model instance
    
    Example:
        stock = upsert_stock(db, 'RELIANCE.NS', 'Reliance Industries', 'NSE')
    """
    # Normalize the symbol to uppercase and remove whitespace for consistency
    symbol = symbol.upper().strip()
    
    # Try to find existing stock by symbol (case-insensitive search)
    stock = db.query(models.Stock).filter(models.Stock.symbol == symbol).first()
    
    if stock:
        # STOCK EXISTS - UPDATE if needed
        changed = False  # Track if any changes were made
        
        # Update name if provided and different from current
        if name and stock.name != name:
            stock.name = name
            changed = True
        
        # Update exchange if provided and different from current
        if exchange and stock.exchange != exchange:
            stock.exchange = exchange
            changed = True
        
        # Only commit to database if changes were actually made
        if changed:
            db.add(stock)      # Mark object as modified
            db.commit()        # Save changes to database
            db.refresh(stock)  # Reload the object from database to get latest state
        
        return stock
    
    else:
        # STOCK DOESN'T EXIST - CREATE new entry
        stock = models.Stock(
            symbol=symbol, 
            name=name, 
            exchange=exchange
        )
        db.add(stock)      # Add new object to session
        db.commit()        # Insert into database
        db.refresh(stock)  # Reload to get auto-generated ID and defaults
        return stock

def get_all_symbols(db: Session) -> List[str]:
    """
    Get a list of all stock symbols in the database.
    Optimized to fetch only symbol column for better performance.
    
    Args:
        db (Session): Database session
    
    Returns:
        List[str]: List of stock symbols
        
    Example:
        symbols = get_all_symbols(db)
        # Returns: ['RELIANCE.NS', 'TCS.NS', 'INFY.NS', ...]
    """
    # Query only the id and symbol columns (more efficient than SELECT *)
    rows = db.query(models.Stock.id, models.Stock.symbol).all()
    
    # Extract just the symbols from the result rows
    return [r.symbol for r in rows]

def get_symbol_id_map(db: Session) -> Dict[str, int]:
    """
    Create a mapping dictionary from stock symbols to their database IDs.
    Useful for bulk operations where you need to reference stocks by ID.
    
    Args:
        db (Session): Database session
    
    Returns:
        Dict[str, int]: Dictionary mapping symbol → database ID
        
    Example:
        symbol_map = get_symbol_id_map(db)
        # Returns: {'RELIANCE.NS': 1, 'TCS.NS': 2, 'INFY.NS': 3, ...}
        stock_id = symbol_map['RELIANCE.NS']  # Get ID for symbol
    """
    # Fetch only the columns we need for the mapping
    rows = db.query(models.Stock.id, models.Stock.symbol).all()
    
    # Create dictionary comprehension: {symbol: id}
    return {r.symbol: r.id for r in rows}

def get_stock_by_symbol(db: Session, symbol: str) -> Optional[models.Stock]:
    """
    Find a single stock by its symbol. Returns None if not found.
    
    Args:
        db (Session): Database session
        symbol (str): Stock symbol to search for
    
    Returns:
        Optional[models.Stock]: Stock object if found, None otherwise
        
    Example:
        stock = get_stock_by_symbol(db, 'RELIANCE.NS')
        if stock:
            print(f"Found: {stock.name}")
        else:
            print("Stock not found")
    """
    # Convert symbol to uppercase for case-insensitive search
    # .first() returns the first match or None if no matches
    return db.query(models.Stock).filter(models.Stock.symbol == symbol.upper()).first()

def search_stocks(db: Session, q: str, limit: int = 50) -> List[models.Stock]:
    """
    Search stocks by symbol or name using case-insensitive pattern matching.
    
    Args:
        db (Session): Database session
        q (str): Search query string
        limit (int): Maximum number of results to return (default: 50)
    
    Returns:
        List[models.Stock]: List of matching Stock objects
        
    Example:
        results = search_stocks(db, 'relian', limit=10)
        # Finds: 'RELIANCE.NS', 'RELIANCE', etc.
    """
    # Create SQL LIKE pattern: '%query%' for partial matching
    pattern = f"%{q}%"
    
    # Query stocks where symbol OR name contains the search pattern
    # ilike() is case-insensitive version of LIKE
    return db.query(models.Stock).filter(
        (models.Stock.symbol.ilike(pattern)) |  # Search in symbol
        (models.Stock.name.ilike(pattern))      # Search in name
    ).limit(limit).all()  # Apply result limit and execute query

def bulk_update_from_mappings(db: Session, mappings: List[Dict]) -> None:
    """
    Efficiently update multiple stocks in a single database operation.
    This is much faster than updating each stock individually.
    
    Args:
        db (Session): Database session
        mappings (List[Dict]): List of dictionaries containing update data.
                              Each dict MUST contain 'id' key and column values to update.
    
    Returns:
        None
        
    Example:
        updates = [
            {'id': 1, 'last_price': 2850.75, 'last_price_at': datetime.utcnow()},
            {'id': 2, 'last_price': 3450.20, 'last_price_at': datetime.utcnow()},
            {'id': 3, 'last_price': 1650.80, 'last_price_at': datetime.utcnow()},
        ]
        bulk_update_from_mappings(db, updates)
    """
    # Early return if no updates to process
    if not mappings:
        return
    
    # Perform bulk update - much more efficient than individual updates
    # This generates a single UPDATE statement for all records
    db.bulk_update_mappings(models.Stock, mappings)
    
    # Commit the transaction to save all changes
    db.commit()