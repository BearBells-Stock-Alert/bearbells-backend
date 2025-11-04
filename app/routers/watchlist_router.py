from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.auth import get_current_user
from app.schemas import WatchlistCreate, WatchlistOut
from app.database import get_db
from app.crud.watchlist import (
    add_watchlist_item,
    remove_watchlist_item,
    get_user_watchlist,
    is_stock_in_watchlist
)


router = APIRouter(prefix="/watchlist", tags=["Watchlist"])


@router.post("/", response_model=WatchlistOut)
def add_to_watchlist(
    payload: WatchlistCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Add a stock to the user's watchlist
    """
    user_id = current_user.id
    stock_id = payload.stock_id

    # Prevent duplicate entries
    if is_stock_in_watchlist(db, user_id, stock_id):
        raise HTTPException(status_code=400, detail="Stock already in watchlist")

    item = add_watchlist_item(db, user_id, stock_id)
    return item


@router.get("/", response_model=List[WatchlistOut])
def get_watchlist(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Get all watchlist items for the logged-in user
    """
    user_id = current_user.id
    items = get_user_watchlist(db, user_id)
    return items


@router.delete("/{stock_id}")
def delete_from_watchlist(
    stock_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Remove a stock from the user's watchlist
    """
    user_id = current_user.id

    success = remove_watchlist_item(db, user_id, stock_id)
    if not success:
        raise HTTPException(status_code=404, detail="Stock not found in watchlist")

    return {"message": "Removed from watchlist"}
