# app/crud/portfolio.py (UPDATED)
"""
Portfolio CRUD operations with automatic stop-loss alert integration
"""

from datetime import datetime
from sqlalchemy.orm import Session
from typing import List, Optional
from app import models, schemas
from app.services.auto_alert_service import AutoAlertService

import logging
logger = logging.getLogger("portfolio_crud")


def add_portfolio_item(
    db: Session,
    user_id: int,
    item_in: schemas.PortfolioItemCreate
) -> models.PortfolioItem:
    """
    Add a stock to user's portfolio.
    
    AUTOMATICALLY creates a stop-loss alert when price falls below buying price.
    
    Args:
        db: Database session
        user_id: ID of the user adding the stock
        item_in: Portfolio item data (stock_symbol or stock_id, buying_price, quantity, note)
    
    Returns:
        Newly created portfolio item
    """
    
    # 🎯 STEP 1: Find the stock by symbol or ID
    stock = None
    if item_in.stock_symbol:
        stock = db.query(models.Stock).filter(
            models.Stock.symbol == item_in.stock_symbol.upper()
        ).first()
        if not stock:
            raise ValueError(f"Stock symbol '{item_in.stock_symbol}' not found")
    elif item_in.stock_id:
        stock = db.query(models.Stock).filter(
            models.Stock.id == item_in.stock_id
        ).first()
        if not stock:
            raise ValueError(f"Stock ID {item_in.stock_id} not found")
    else:
        raise ValueError("Either stock_symbol or stock_id must be provided")
    
    # 🎯 STEP 2: Validate required fields
    if item_in.buying_price is None or item_in.buying_price <= 0:
        raise ValueError("Buying price must be positive")
    
    if item_in.quantity is None or item_in.quantity <= 0:
        raise ValueError("Quantity must be positive")
    
    # 🎯 STEP 3: Create the portfolio item
    portfolio_item = models.PortfolioItem(
        user_id=user_id,
        stock_id=stock.id,
        buying_price=item_in.buying_price,
        quantity=item_in.quantity,
        note=item_in.note,
        enabled=item_in.enabled if item_in.enabled is not None else True
    )
    
    # 🎯 STEP 4: Calculate initial profit/loss
    if stock.last_price:
        portfolio_item.current_value = portfolio_item.quantity * stock.last_price
        total_invested = portfolio_item.quantity * portfolio_item.buying_price
        portfolio_item.profit_loss = portfolio_item.current_value - total_invested
    
    # 🎯 STEP 5: Save portfolio item to database
    db.add(portfolio_item)
    db.commit()
    db.refresh(portfolio_item)
    
    # 🎯 STEP 6: AUTOMATICALLY create stop-loss alert
    try:
        auto_alert = AutoAlertService.create_auto_stop_loss_alert(db, portfolio_item)
        logger.info(
            f"✅ Portfolio item {portfolio_item.id} added with auto stop-loss alert "
            f"at ₹{portfolio_item.buying_price}"
        )
    except Exception as e:
        logger.error(
            f"⚠️ Portfolio item created but auto-alert failed: {e}. "
            f"Manual alert can be created later."
        )
    
    return portfolio_item


def get_user_portfolio(
    db: Session,
    user_id: int
) -> List[models.PortfolioItem]:
    """
    Get all portfolio items for a user, with stock information and calculated values.
    """
    portfolio_items = db.query(models.PortfolioItem).filter(
        models.PortfolioItem.user_id == user_id,
        models.PortfolioItem.enabled == True
    ).all()
    
    # 💰 Update profit/loss for each item based on current stock prices
    for item in portfolio_items:
        if item.stock and item.stock.last_price:
            item.current_value = item.quantity * item.stock.last_price
            total_invested = item.quantity * item.buying_price
            item.profit_loss = item.current_value - total_invested
    
    return portfolio_items


def get_portfolio_items_in_loss(
    db: Session,
    user_id: int
) -> List[models.PortfolioItem]:
    """
    Get portfolio items where current price is below buying price (in loss).
    
    Useful for dashboard showing at-risk holdings.
    """
    items_in_loss = []
    portfolio_items = get_user_portfolio(db, user_id)
    
    for item in portfolio_items:
        if item.stock and item.stock.last_price:
            if item.stock.last_price < item.buying_price:
                items_in_loss.append(item)
    
    return sorted(
        items_in_loss,
        key=lambda x: (x.profit_loss / (x.quantity * x.buying_price) * 100),
        reverse=False  # Most negative first
    )


def get_portfolio_summary(
    db: Session,
    user_id: int
) -> dict:
    """
    Get comprehensive portfolio summary including loss analysis.
    
    Returns metrics for dashboard display.
    """
    portfolio_items = get_user_portfolio(db, user_id)
    items_in_loss = get_portfolio_items_in_loss(db, user_id)
    
    total_invested = 0
    total_current_value = 0
    total_profit_loss = 0
    total_quantity = 0
    items_count = len(portfolio_items)
    items_in_loss_count = len(items_in_loss)
    
    for item in portfolio_items:
        total_quantity += item.quantity
        total_invested += item.quantity * item.buying_price
        if item.current_value:
            total_current_value += item.current_value
        if item.profit_loss:
            total_profit_loss += item.profit_loss
    
    profit_loss_percent = 0
    if total_invested > 0:
        profit_loss_percent = (total_profit_loss / total_invested) * 100
    
    return {
        "total_invested": round(total_invested, 2),
        "total_current_value": round(total_current_value, 2),
        "total_profit_loss": round(total_profit_loss, 2),
        "total_profit_loss_percent": round(profit_loss_percent, 2),
        "total_quantity": total_quantity,
        "items_count": items_count,
        "items_in_loss_count": items_in_loss_count,
        "items_in_profit_count": items_count - items_in_loss_count,
        "at_risk": items_in_loss_count > 0,
        "risk_level": _calculate_risk_level(profit_loss_percent, items_in_loss_count)
    }


def _calculate_risk_level(profit_loss_percent: float, items_in_loss: int) -> str:
    """Calculate portfolio risk level"""
    if profit_loss_percent < -10 or items_in_loss > 3:
        return "HIGH"
    elif profit_loss_percent < -5 or items_in_loss > 1:
        return "MEDIUM"
    elif profit_loss_percent < 0:
        return "LOW"
    else:
        return "NONE"


def remove_portfolio_item(
    db: Session,
    user_id: int,
    item_id: int
) -> bool:
    """
    Remove a portfolio item (soft delete - set enabled=False).
    
    ALSO removes associated auto stop-loss alert.
    """
    portfolio_item = db.query(models.PortfolioItem).filter(
        models.PortfolioItem.id == item_id,
        models.PortfolioItem.user_id == user_id
    ).first()
    
    if not portfolio_item:
        return False
    
    # 🎯 Remove auto stop-loss alert
    try:
        AutoAlertService.remove_auto_stop_loss_alert(db, item_id)
    except Exception as e:
        logger.error(f"Failed to remove auto alert: {e}")
    
    # Soft delete portfolio item
    portfolio_item.enabled = False
    db.commit()
    
    return True


def update_portfolio_item(
    db: Session,
    user_id: int,
    item_id: int,
    item_update: schemas.PortfolioItemUpdate
) -> Optional[models.PortfolioItem]:
    """
    Update a portfolio item (quantity, note, etc.).
    
    ALSO updates associated auto stop-loss alert if buying price changes.
    """
    portfolio_item = db.query(models.PortfolioItem).filter(
        models.PortfolioItem.id == item_id,
        models.PortfolioItem.user_id == user_id
    ).first()
    
    if not portfolio_item:
        return None
    
    old_buying_price = portfolio_item.buying_price
    
    # 🎯 Update fields
    if item_update.quantity is not None:
        portfolio_item.quantity = item_update.quantity
    if item_update.note is not None:
        portfolio_item.note = item_update.note
    if item_update.enabled is not None:
        portfolio_item.enabled = item_update.enabled
    
    # 🎯 Handle buying price changes
    if item_update.buying_price is not None:
        new_buying_price = item_update.buying_price
        portfolio_item.buying_price = new_buying_price
        
        # Update auto stop-loss alert if buying price changed
        try:
            AutoAlertService.update_auto_stop_loss_alert(
                db,
                portfolio_item,
                old_buying_price,
                new_buying_price
            )
        except Exception as e:
            logger.error(f"Failed to update auto alert: {e}")
    
    # 💰 Recalculate profit/loss
    if portfolio_item.stock and portfolio_item.stock.last_price:
        portfolio_item.current_value = portfolio_item.quantity * portfolio_item.stock.last_price
        total_invested = portfolio_item.quantity * portfolio_item.buying_price
        portfolio_item.profit_loss = portfolio_item.current_value - total_invested
    
    portfolio_item.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(portfolio_item)
    
    return portfolio_item


def enable_auto_alerts_for_user(
    db: Session,
    user_id: int
) -> dict:
    """
    Bulk operation to enable auto stop-loss alerts for all portfolio items.
    
    Useful if user wants to retroactively enable auto-alerts on existing portfolio.
    """
    try:
        created_count, skipped_count = AutoAlertService.enable_auto_alerts_for_all_items(
            db,
            user_id
        )
        
        return {
            "status": "success",
            "message": f"Created {created_count} auto alerts, skipped {skipped_count} existing",
            "created": created_count,
            "skipped": skipped_count
        }
    except Exception as e:
        logger.error(f"Failed to enable auto alerts: {e}")
        return {
            "status": "error",
            "message": str(e),
            "created": 0,
            "skipped": 0
        }