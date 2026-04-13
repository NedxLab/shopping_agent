from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from app.models.user import User
from app.models.order import Order

async def get_order_status(
    db: AsyncSession,
    user: User,
    order_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Returns order status.
    """
    if order_id == "latest":
        # Get most recent order
        result = await db.execute(
            select(Order).where(Order.user_id == user.id)
            .order_by(desc(Order.created_at))
            .limit(1)
        )
        order = result.scalar_one_or_none()
    else:
        result = await db.execute(
            select(Order).where(Order.id == order_id, Order.user_id == user.id)
        )
        order = result.scalar_one_or_none()
    
    if not order:
        return {"error": "Order not found"}
    
    return {
        "order_id": str(order.id),
        "status": order.status,
        "total_amount": float(order.total_amount),
        "created_at": order.created_at.isoformat(),
    }

async def list_orders(
    db: AsyncSession,
    user: User,
    page: int = 1,
    limit: int = 10,
) -> Dict[str, Any]:
    """
    Returns paginated order history.
    """
    offset = (page - 1) * limit
    result = await db.execute(
        select(Order).where(Order.user_id == user.id)
        .order_by(desc(Order.created_at))
        .offset(offset)
        .limit(limit)
    )
    orders = result.scalars().all()
    
    return {
        "orders": [
            {
                "id": str(order.id),
                "status": order.status,
                "total_amount": float(order.total_amount),
                "created_at": order.created_at.isoformat(),
            }
            for order in orders
        ],
        "page": page,
        "limit": limit,
    }