# app/routers/portfolio_router.py (UPDATED)
"""
Portfolio management endpoints with automatic stop-loss alert integration
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from app import database, schemas, models
from app.crud import portfolio as portfolio_crud
from app.services.auto_alert_service import AutoAlertService

import logging
logger = logging.getLogger("portfolio_router")

router = APIRouter(prefix="/portfolio", tags=["Portfolio"])


def get_current_user(
    user_id: int,
    db: Session = Depends(database.get_db)
) -> models.User:
    """Get user by ID from query parameter"""
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        available_users = db.query(models.User.id, models.User.email).all()
        available_users_str = ", ".join([f"ID {u.id} ({u.email})" for u in available_users])
        
        raise HTTPException(
            status_code=404, 
            detail=f"User ID {user_id} not found. Available users: {available_users_str}"
        )
    
    logger.info(f"🎯 Operating on portfolio for: {user.email} (ID: {user.id})")
    return user


# ============================================================================
# CORE PORTFOLIO ENDPOINTS
# ============================================================================

@router.post("/", response_model=schemas.PortfolioItemOut)
def add_to_portfolio(
    item_in: schemas.PortfolioItemCreate,
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(database.get_db)
):
    """
    Add a stock to user's portfolio.
    
    🔔 AUTOMATICALLY creates a stop-loss alert that triggers when 
    the stock price falls to or below the buying price.
    
    Example: POST /portfolio/?user_id=2
    
    Request Body:
    {
        "stock_symbol": "RELIANCE.NS",
        "buying_price": 2400.0,
        "quantity": 10,
        "note": "First purchase"
    }
    
    Response includes the auto-created stop-loss alert reference.
    """
    try:
        portfolio_item = portfolio_crud.add_portfolio_item(db, current_user.id, item_in)
        
        logger.info(
            f"✅ Portfolio item added for user {current_user.id}. "
            f"Auto stop-loss alert created at ₹{portfolio_item.buying_price}"
        )
        
        return portfolio_item
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"❌ Error adding to portfolio: {e}")
        raise HTTPException(status_code=500, detail=f"Error adding to portfolio: {str(e)}")


@router.get("/", response_model=List[schemas.PortfolioItemOut])
def get_user_portfolio(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(database.get_db)
):
    """
    Get portfolio for specified user.
    
    Example: GET /portfolio/?user_id=2
    """
    try:
        portfolio_items = portfolio_crud.get_user_portfolio(db, current_user.id)
        return portfolio_items
    except Exception as e:
        logger.error(f"❌ Error fetching portfolio: {e}")
        raise HTTPException(status_code=500, detail=f"Error fetching portfolio: {str(e)}")


@router.get("/summary")
def get_portfolio_summary(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(database.get_db)
):
    """
    Get comprehensive portfolio summary with loss analysis.
    
    Includes:
    - Total invested amount
    - Current portfolio value
    - Total profit/loss in ₹ and %
    - Number of items in loss
    - Risk level assessment
    
    Example: GET /portfolio/summary?user_id=2
    """
    try:
        summary = portfolio_crud.get_portfolio_summary(db, current_user.id)
        return {
            "user_id": current_user.id,
            "summary": summary
        }
    except Exception as e:
        logger.error(f"❌ Error fetching portfolio summary: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/in-loss")
def get_portfolio_items_in_loss(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(database.get_db)
):
    """
    Get all portfolio items that are currently in loss.
    
    Useful for:
    - Dashboard warning indicators
    - Risk assessment
    - Identifying positions to review
    
    Returns items sorted by loss percentage (worst first).
    
    Example: GET /portfolio/in-loss?user_id=2
    """
    try:
        items_in_loss = portfolio_crud.get_portfolio_items_in_loss(db, current_user.id)
        
        result = []
        for item in items_in_loss:
            if item.stock and item.stock.last_price:
                loss_percent = ((item.stock.last_price - item.buying_price) / item.buying_price) * 100
                result.append({
                    "portfolio_item": item,
                    "loss_amount": item.profit_loss,
                    "loss_percent": loss_percent,
                    "buying_price": item.buying_price,
                    "current_price": item.stock.last_price
                })
        
        return {
            "user_id": current_user.id,
            "items_in_loss": result,
            "count": len(result)
        }
    except Exception as e:
        logger.error(f"❌ Error fetching items in loss: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.delete("/{item_id}")
def remove_from_portfolio(
    item_id: int,
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(database.get_db)
):
    """
    Remove a portfolio item.
    
    🔔 Also removes the associated automatic stop-loss alert.
    
    Example: DELETE /portfolio/5?user_id=2
    """
    success = portfolio_crud.remove_portfolio_item(db, current_user.id, item_id)
    
    if not success:
        raise HTTPException(status_code=404, detail="Portfolio item not found")
    
    logger.info(f"✅ Portfolio item {item_id} removed and auto-alert deleted")
    return {"message": "Portfolio item removed successfully"}


@router.patch("/{item_id}", response_model=schemas.PortfolioItemOut)
def update_portfolio_item(
    item_id: int,
    item_update: schemas.PortfolioItemUpdate,
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(database.get_db)
):
    """
    Update a portfolio item (quantity, buying price, note, etc.).
    
    🔔 If buying price is updated, the automatic stop-loss alert threshold 
    is also updated to match the new buying price.
    
    Example: PATCH /portfolio/5?user_id=2
    
    Request Body:
    {
        "quantity": 15,
        "buying_price": 2350.0,
        "note": "Increased position + averaged down"
    }
    """
    updated_item = portfolio_crud.update_portfolio_item(
        db,
        current_user.id,
        item_id,
        item_update
    )
    
    if not updated_item:
        raise HTTPException(status_code=404, detail="Portfolio item not found")
    
    logger.info(f"✅ Portfolio item {item_id} updated")
    return updated_item


# ============================================================================
# STOP-LOSS ALERT MANAGEMENT
# ============================================================================

@router.get("/{item_id}/auto-alert")
def get_auto_alert_for_item(
    item_id: int,
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(database.get_db)
):
    """
    Get the automatic stop-loss alert for a portfolio item.
    
    Returns alert details including:
    - Alert ID
    - Threshold (buying price)
    - Enabled status
    - Last triggered time
    
    Example: GET /portfolio/5/auto-alert?user_id=2
    """
    try:
        # Verify portfolio item belongs to user
        portfolio_item = db.query(models.PortfolioItem).filter(
            models.PortfolioItem.id == item_id,
            models.PortfolioItem.user_id == current_user.id
        ).first()
        
        if not portfolio_item:
            raise HTTPException(status_code=404, detail="Portfolio item not found")
        
        # Get auto alert
        auto_alert = db.query(models.Alert).filter(
            models.Alert.portfolio_item_id == item_id,
            models.Alert.alert_type == "stop_loss_auto"
        ).first()
        
        if not auto_alert:
            raise HTTPException(status_code=404, detail="No auto stop-loss alert found")
        
        return {
            "alert_id": auto_alert.id,
            "portfolio_item_id": auto_alert.portfolio_item_id,
            "alert_type": auto_alert.alert_type,
            "threshold": auto_alert.threshold,
            "buying_price": portfolio_item.buying_price,
            "current_price": portfolio_item.stock.last_price if portfolio_item.stock else None,
            "enabled": auto_alert.enabled,
            "last_triggered_at": auto_alert.last_triggered_at,
            "created_at": auto_alert.created_at
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error fetching auto alert: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.post("/{item_id}/auto-alert/toggle")
def toggle_auto_alert(
    item_id: int,
    enabled: bool = Query(..., description="Enable or disable the auto-alert"),
    user_id: int = Query(...),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(database.get_db)
):
    """
    Enable or disable the automatic stop-loss alert for a portfolio item.
    
    Example: POST /portfolio/5/auto-alert/toggle?user_id=2&enabled=false
    """
    try:
        # Verify portfolio item belongs to user
        portfolio_item = db.query(models.PortfolioItem).filter(
            models.PortfolioItem.id == item_id,
            models.PortfolioItem.user_id == current_user.id
        ).first()
        
        if not portfolio_item:
            raise HTTPException(status_code=404, detail="Portfolio item not found")
        
        # Get auto alert
        auto_alert = db.query(models.Alert).filter(
            models.Alert.portfolio_item_id == item_id,
            models.Alert.alert_type == "stop_loss_auto"
        ).first()
        
        if not auto_alert:
            raise HTTPException(status_code=404, detail="No auto stop-loss alert found")
        
        # Toggle enabled status
        auto_alert.enabled = enabled
        db.commit()
        db.refresh(auto_alert)
        
        status = "enabled" if enabled else "disabled"
        logger.info(f"✅ Auto alert {auto_alert.id} {status}")
        
        return {
            "status": "success",
            "message": f"Auto-alert {status}",
            "alert_id": auto_alert.id,
            "enabled": auto_alert.enabled
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error toggling auto alert: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# ============================================================================
# BULK OPERATIONS
# ============================================================================

@router.post("/bulk/enable-auto-alerts")
def bulk_enable_auto_alerts(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(database.get_db)
):
    """
    Bulk operation: Enable automatic stop-loss alerts for ALL portfolio items
    that don't already have one.
    
    Useful for:
    - Retroactively enabling auto-alerts on existing portfolio
    - Migration from manual to automatic alerts
    
    Example: POST /portfolio/bulk/enable-auto-alerts?user_id=2
    """
    try:
        result = portfolio_crud.enable_auto_alerts_for_user(db, current_user.id)
        
        logger.info(
            f"✅ Bulk auto-alert operation: {result['created']} created, {result['skipped']} skipped"
        )
        
        return result
    except Exception as e:
        logger.error(f"❌ Bulk operation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# ============================================================================
# UTILITY ENDPOINTS
# ============================================================================

@router.get("/users/")
def list_available_users(db: Session = Depends(database.get_db)):
    """
    List all available users in the system.
    Helpful for testing to know which user_ids are available.
    """
    users = db.query(models.User).all()
    return {
        "available_users": [
            {"id": user.id, "email": user.email, "name": user.name} 
            for user in users
        ]
    }


@router.get("/at-risk-analysis")
def get_at_risk_analysis(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(database.get_db)
):
    """
    Comprehensive at-risk analysis showing:
    - All items below buying price
    - Loss amounts and percentages
    - Total exposure to loss
    - Recommendation status
    
    Example: GET /portfolio/at-risk-analysis?user_id=2
    """
    try:
        items_in_loss = AutoAlertService.get_portfolio_items_below_cost(db, current_user.id)
        
        if not items_in_loss:
            return {
                "status": "healthy",
                "items_in_loss": [],
                "total_loss": 0,
                "message": "All portfolio items are in profit! 🎉"
            }
        
        total_loss = sum(item['loss_amount'] for item in items_in_loss)
        
        return {
            "status": "at_risk",
            "items_count": len(items_in_loss),
            "items_in_loss": items_in_loss,
            "total_loss": round(total_loss, 2),
            "message": f"{len(items_in_loss)} items are in loss. Consider your strategy.",
            "recommendations": [
                "Review each position's fundamentals",
                "Set profit targets and stop losses",
                "Consider averaging down or exiting",
                "Diversify your portfolio"
            ]
        }
    except Exception as e:
        logger.error(f"❌ Error in at-risk analysis: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")