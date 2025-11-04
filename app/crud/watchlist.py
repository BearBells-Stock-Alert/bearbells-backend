from sqlalchemy.orm import Session
from app import models


def add_watchlist_item(db: Session, user_id: int, stock_id: int):
    """
    Add a stock to user's watchlist.
    Prevent duplicates.
    """
    # Check if already exists
    existing = db.query(models.WatchlistItem).filter(
        models.WatchlistItem.user_id == user_id,
        models.WatchlistItem.stock_id == stock_id
    ).first()

    if existing:
        return existing  # avoid duplicate entry

    item = models.WatchlistItem(
        user_id=user_id,
        stock_id=stock_id
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def remove_watchlist_item(db: Session, user_id: int, stock_id: int):
    """
    Remove stock from watchlist.
    """
    item = db.query(models.WatchlistItem).filter(
        models.WatchlistItem.user_id == user_id,
        models.WatchlistItem.stock_id == stock_id
    ).first()

    if item:
        db.delete(item)
        db.commit()
        return True

    return False


def get_user_watchlist(db: Session, user_id: int):
    """
    Return all user's watchlist items
    including joined stock details.
    """
    return db.query(models.WatchlistItem).filter(
        models.WatchlistItem.user_id == user_id
    ).all()


def is_stock_in_watchlist(db: Session, user_id: int, stock_id: int):
    """
    Helper: check if stock already in watchlist
    """
    return db.query(models.WatchlistItem).filter(
        models.WatchlistItem.user_id == user_id,
        models.WatchlistItem.stock_id == stock_id
    ).first() is not None
