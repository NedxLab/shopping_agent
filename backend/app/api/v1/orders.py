from fastapi import APIRouter, Depends, HTTPException, Request, Header
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.api.deps import get_db, get_current_user
from app.models.user import User
from app.models.cart import Cart
from app.models.order import Order, OrderItem
from app.schemas.order import OrderResponse, CheckoutSessionResponse
from app.services.stripe_service import StripeService
from app.core.config import settings

router = APIRouter()

@router.post("/checkout", response_model=CheckoutSessionResponse)
async def create_checkout_session(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Initiate Stripe checkout for the current user's cart.
    """
    # Fetch cart with items
    cart_result = await db.execute(
        select(Cart)
        .options(selectinload(Cart.items))
        .where(Cart.user_id == user.id)
    )
    cart = cart_result.scalars().first()
    
    if not cart or not cart.items:
        raise HTTPException(status_code=400, detail="Cart is empty")
        
    session_data = StripeService.create_checkout_session(cart, user.email)
    
    # Create a pending order in our DB
    # Fetching total_amount (simplified for demo)
    total_amount = sum([100.0 * item.quantity for item in cart.items]) # Replace with real prices
    
    order = Order(
        user_id=user.id,
        status="pending",
        total_amount=total_amount,
        stripe_session_id=session_data["session_id"]
    )
    db.add(order)
    
    # Snapshot items into OrderItems
    for item in cart.items:
        order_item = OrderItem(
            order_id=order.id, # will be populated on flush/commit
            product_id=item.product_id,
            variant_id=item.variant_id,
            quantity=item.quantity,
            unit_price=100.0, # replace with real price
            product_name=f"Product {item.product_id}" # replace with real name
        )
        order.items.append(order_item)
        
    await db.commit()
    
    return session_data

@router.post("/webhook")
async def stripe_webhook(
    request: Request,
    stripe_signature: str = Header(None),
    db: AsyncSession = Depends(get_db)
):
    """
    Handle Stripe webhooks to confirm payments.
    """
    payload = await request.body()
    try:
        event = StripeService.verify_webhook(payload, stripe_signature)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']
        stripe_session_id = session['id']
        
        # Mark order as processing/confirmed
        result = await db.execute(
            select(Order).where(Order.stripe_session_id == stripe_session_id)
        )
        order = result.scalars().first()
        if order:
            order.status = "confirmed"
            
            # Clear user's cart
            from app.models.cart import CartItem
            from sqlalchemy import delete
            cart_result = await db.execute(select(Cart).where(Cart.user_id == order.user_id))
            cart = cart_result.scalars().first()
            if cart:
                await db.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
            
            await db.commit()
            
    return {"status": "success"}
