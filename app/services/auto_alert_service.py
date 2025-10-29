# app/services/auto_alert_service.py
"""
Service to automatically create and manage stop-loss alerts
when stock price falls below portfolio item buying price.
"""

import logging
from datetime import datetime
from sqlalchemy.orm import Session
from typing import List, Dict, Tuple

from app import models

logger = logging.getLogger("auto_alert_service")


class AutoAlertService:
    """
    Automatically creates and manages stop-loss alerts for portfolio items.
    
    Features:
    - Create stop-loss alert when portfolio item is added
    - Update stop-loss alert when buying price changes
    - Track existing auto-generated alerts
    - Alert user when price falls below buying price
    """
    
    ALERT_TYPE = "stop_loss_auto"  # Special type to identify auto-generated alerts
    
    @staticmethod
    def create_auto_stop_loss_alert(
        db: Session,
        portfolio_item: models.PortfolioItem
    ) -> models.Alert:
        """
        Create an automatic stop-loss alert for a portfolio item.
        
        Alert triggers when stock price falls to or below buying price (lte).
        
        Args:
            db: Database session
            portfolio_item: Portfolio item with buying_price set
        
        Returns:
            Created Alert model instance
        
        Example:
            When user buys 10 shares at ₹2400:
            - Portfolio item created with buying_price = 2400
            - Auto stop-loss alert created with threshold = 2400
            - Alert triggers if price drops to ₹2400 or below
        """
        try:
            # Check if auto alert already exists for this portfolio item
            existing_alert = db.query(models.Alert).filter(
                models.Alert.portfolio_item_id == portfolio_item.id,
                models.Alert.alert_type == AutoAlertService.ALERT_TYPE
            ).first()
            
            if existing_alert:
                logger.info(
                    f"⚠️ Auto alert already exists for portfolio item {portfolio_item.id}. "
                    f"Updating threshold from {existing_alert.threshold} to {portfolio_item.buying_price}"
                )
                # Update existing alert with new buying price
                existing_alert.threshold = portfolio_item.buying_price
                db.commit()
                db.refresh(existing_alert)
                return existing_alert
            
            # Create new auto stop-loss alert
            alert = models.Alert(
                user_id=portfolio_item.user_id,
                stock_id=portfolio_item.stock_id,
                portfolio_item_id=portfolio_item.id,
                alert_type=AutoAlertService.ALERT_TYPE,
                threshold=portfolio_item.buying_price,  # Alert when price <= buying_price
                comparison="lte",  # Less than or equal to
                enabled=True
            )
            
            db.add(alert)
            db.commit()
            db.refresh(alert)
            
            logger.info(
                f"✅ Auto stop-loss alert created for portfolio item {portfolio_item.id} "
                f"with threshold ₹{portfolio_item.buying_price}"
            )
            return alert
        
        except Exception as e:
            logger.error(f"❌ Error creating auto alert: {e}")
            raise
    
    @staticmethod
    def update_auto_stop_loss_alert(
        db: Session,
        portfolio_item: models.PortfolioItem,
        old_buying_price: float,
        new_buying_price: float
    ) -> models.Alert:
        """
        Update stop-loss alert when buying price of portfolio item changes.
        
        Args:
            db: Database session
            portfolio_item: Portfolio item being updated
            old_buying_price: Previous buying price
            new_buying_price: New buying price
        
        Returns:
            Updated Alert instance
        """
        try:
            alert = db.query(models.Alert).filter(
                models.Alert.portfolio_item_id == portfolio_item.id,
                models.Alert.alert_type == AutoAlertService.ALERT_TYPE
            ).first()
            
            if not alert:
                logger.warning(
                    f"⚠️ No auto alert found for portfolio item {portfolio_item.id}. "
                    f"Creating new one."
                )
                return AutoAlertService.create_auto_stop_loss_alert(db, portfolio_item)
            
            # Update threshold
            alert.threshold = new_buying_price
            alert.updated_at = datetime.utcnow()
            db.commit()
            db.refresh(alert)
            
            logger.info(
                f"✅ Auto alert updated: {old_buying_price} → {new_buying_price} "
                f"for portfolio item {portfolio_item.id}"
            )
            return alert
        
        except Exception as e:
            logger.error(f"❌ Error updating auto alert: {e}")
            raise
    
    @staticmethod
    def remove_auto_stop_loss_alert(
        db: Session,
        portfolio_item_id: int
    ) -> bool:
        """
        Remove auto stop-loss alert when portfolio item is deleted/disabled.
        
        Args:
            db: Database session
            portfolio_item_id: ID of portfolio item being removed
        
        Returns:
            True if successful
        """
        try:
            alert = db.query(models.Alert).filter(
                models.Alert.portfolio_item_id == portfolio_item_id,
                models.Alert.alert_type == AutoAlertService.ALERT_TYPE
            ).first()
            
            if not alert:
                logger.warning(f"⚠️ No auto alert found for portfolio item {portfolio_item_id}")
                return False
            
            db.delete(alert)
            db.commit()
            
            logger.info(f"✅ Auto alert removed for portfolio item {portfolio_item_id}")
            return True
        
        except Exception as e:
            logger.error(f"❌ Error removing auto alert: {e}")
            raise
    
    @staticmethod
    def get_auto_alerts_for_user(
        db: Session,
        user_id: int
    ) -> List[models.Alert]:
        """
        Get all auto stop-loss alerts for a user.
        
        Args:
            db: Database session
            user_id: User ID
        
        Returns:
            List of auto stop-loss alerts
        """
        return db.query(models.Alert).filter(
            models.Alert.user_id == user_id,
            models.Alert.alert_type == AutoAlertService.ALERT_TYPE,
            models.Alert.enabled == True
        ).all()
    
    @staticmethod
    def get_portfolio_items_below_cost(
        db: Session,
        user_id: int
    ) -> List[Dict]:
        """
        Get all portfolio items where current price is below buying price.
        Useful for dashboard/reporting.
        
        Args:
            db: Database session
            user_id: User ID
        
        Returns:
            List of dicts with portfolio item details and loss info
        
        Example:
            [
                {
                    'portfolio_item_id': 1,
                    'stock_symbol': 'RELIANCE.NS',
                    'buying_price': 2500,
                    'current_price': 2300,
                    'loss_amount': 200,
                    'loss_percent': 8.0,
                    'quantity': 10
                }
            ]
        """
        try:
            portfolio_items = db.query(models.PortfolioItem).filter(
                models.PortfolioItem.user_id == user_id,
                models.PortfolioItem.enabled == True
            ).all()
            
            below_cost = []
            
            for item in portfolio_items:
                if not item.stock or not item.stock.last_price:
                    continue
                
                current_price = item.stock.last_price
                buying_price = item.buying_price
                
                if current_price < buying_price:
                    loss_amount = (current_price - buying_price) * item.quantity
                    loss_percent = ((current_price - buying_price) / buying_price) * 100
                    
                    below_cost.append({
                        'portfolio_item_id': item.id,
                        'stock_symbol': item.stock.symbol,
                        'stock_name': item.stock.name,
                        'buying_price': buying_price,
                        'current_price': current_price,
                        'quantity': item.quantity,
                        'loss_amount': loss_amount,
                        'loss_percent': loss_percent,
                        'difference': current_price - buying_price
                    })
            
            return sorted(below_cost, key=lambda x: x['loss_percent'], reverse=True)
        
        except Exception as e:
            logger.error(f"❌ Error getting portfolio items below cost: {e}")
            raise
    
    @staticmethod
    def enable_auto_alerts_for_all_items(
        db: Session,
        user_id: int
    ) -> Tuple[int, int]:
        """
        Create auto stop-loss alerts for all existing portfolio items that don't have one.
        Useful for bulk operations or migrations.
        
        Args:
            db: Database session
            user_id: User ID
        
        Returns:
            Tuple of (created_count, skipped_count)
        """
        try:
            portfolio_items = db.query(models.PortfolioItem).filter(
                models.PortfolioItem.user_id == user_id,
                models.PortfolioItem.enabled == True
            ).all()
            
            created_count = 0
            skipped_count = 0
            
            for item in portfolio_items:
                existing_alert = db.query(models.Alert).filter(
                    models.Alert.portfolio_item_id == item.id,
                    models.Alert.alert_type == AutoAlertService.ALERT_TYPE
                ).first()
                
                if existing_alert:
                    skipped_count += 1
                else:
                    try:
                        AutoAlertService.create_auto_stop_loss_alert(db, item)
                        created_count += 1
                    except Exception as e:
                        logger.error(f"Failed to create alert for item {item.id}: {e}")
            
            logger.info(
                f"✅ Auto alerts bulk creation: {created_count} created, {skipped_count} skipped"
            )
            return created_count, skipped_count
        
        except Exception as e:
            logger.error(f"❌ Error in bulk alert creation: {e}")
            raise


# ============================================================================
# ENHANCED ALERT NOTIFICATION (Updated from notification_service.py)
# ============================================================================

def should_trigger_alert_with_label(alert: models.Alert, current_price: float) -> Tuple[bool, str]:
    """
    Determine if alert should trigger and return human-readable label.
    
    Args:
        alert: Alert model instance
        current_price: Current stock price
    
    Returns:
        Tuple of (should_trigger: bool, label: str)
    """
    comparison = alert.comparison
    threshold = alert.threshold
    
    # Determine label based on alert type
    if alert.alert_type == "stop_loss_auto":
        label = "⚠️ STOP LOSS - Price below buying cost"
    elif alert.alert_type == "target":
        label = "🎯 TARGET PRICE reached"
    elif alert.alert_type == "stop_loss":
        label = "🛑 STOP LOSS triggered"
    elif alert.alert_type == "52w_high":
        label = "📈 52-WEEK HIGH reached"
    elif alert.alert_type == "52w_low":
        label = "📉 52-WEEK LOW reached"
    else:
        label = f"📊 Alert: {alert.alert_type}"
    
    # Check conditions
    if comparison == "gte":
        return current_price >= threshold, label
    elif comparison == "lte":
        return current_price <= threshold, label
    elif comparison == "eq":
        return abs(current_price - threshold) < 0.01, label
    elif comparison == "gt":
        return current_price > threshold, label
    elif comparison == "lt":
        return current_price < threshold, label
    
    return False, label


def generate_auto_alert_message(alert_data: dict) -> str:
    """
    Generate alert message specifically for auto stop-loss alerts.
    
    Args:
        alert_data: Dictionary with alert info
    
    Returns:
        Formatted alert message
    """
    return f"""
*⚠️ STOP LOSS ALERT - Price Below Buying Cost*

*Stock:* {alert_data['stock_symbol']}
*{alert_data['stock_name']}*

*Your Buying Price:* ₹{alert_data['buying_price']}
*Current Price:* ₹{alert_data['current_price']}
*Loss Per Share:* ₹{alert_data['loss_per_share']:.2f} ({alert_data['loss_percent']:.2f}%)

*Total Loss:* ₹{alert_data['total_loss']:.2f}
*Quantity:* {alert_data['quantity']} shares

⚠️ Your position is in loss. Consider reviewing your strategy.

    """.strip()


def generate_auto_alert_html(alert_data: dict) -> str:
    """
    Generate HTML email for auto stop-loss alerts.
    
    Args:
        alert_data: Dictionary with alert info
    
    Returns:
        HTML string for email
    """
    loss_color = "#e74c3c" if alert_data['loss_percent'] > 5 else "#f39c12"
    
    return f"""
    <html>
        <body style="font-family: Arial, sans-serif;">
            <h2 style="color: #e74c3c;">⚠️ Stop Loss Alert - Price Below Cost</h2>
            
            <div style="background-color: #fff3cd; padding: 15px; border-left: 4px solid #e74c3c; border-radius: 5px;">
                <p><strong>Stock:</strong> {alert_data['stock_symbol']} ({alert_data['stock_name']})</p>
                
                <table style="width: 100%; margin: 15px 0;">
                    <tr>
                        <td style="padding: 10px;"><strong>Your Buying Price:</strong></td>
                        <td style="padding: 10px; text-align: right;">₹{alert_data['buying_price']}</td>
                    </tr>
                    <tr style="background-color: #ffebee;">
                        <td style="padding: 10px;"><strong>Current Price:</strong></td>
                        <td style="padding: 10px; text-align: right; color: #e74c3c;"><strong>₹{alert_data['current_price']}</strong></td>
                    </tr>
                    <tr>
                        <td style="padding: 10px;"><strong>Loss Per Share:</strong></td>
                        <td style="padding: 10px; text-align: right; color: #e74c3c;">₹{alert_data['loss_per_share']:.2f} ({alert_data['loss_percent']:.2f}%)</td>
                    </tr>
                    <tr style="background-color: #ffebee; font-weight: bold;">
                        <td style="padding: 10px;"><strong>Total Loss:</strong></td>
                        <td style="padding: 10px; text-align: right; color: #e74c3c;">₹{alert_data['total_loss']:.2f}</td>
                    </tr>
                    <tr>
                        <td style="padding: 10px;"><strong>Quantity Held:</strong></td>
                        <td style="padding: 10px; text-align: right;">{alert_data['quantity']} shares</td>
                    </tr>
                </table>
            </div>
            
            <p style="margin-top: 20px; color: #7f8c8d;">
                Your position is currently in loss. 
                Review your investment strategy and consider your next steps.
            </p>
            
            <p style="margin-top: 20px;">
                <a href="https://bearbells.com/portfolio" style="background-color: #e74c3c; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">
                    View Portfolio
                </a>
            </p>
            
            <hr style="margin-top: 30px; color: #ecf0f1;">
            <p style="color: #7f8c8d; font-size: 12px;">
                This is an automated alert from BearBells.
                <a href="https://bearbells.com/settings/alerts" style="color: #e74c3c;">Manage alerts</a>
            </p>
        </body>
    </html>
    """