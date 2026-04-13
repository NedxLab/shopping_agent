from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from sqlalchemy.orm import selectinload
from typing import Optional
from uuid import UUID

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.models.product import ProductVariant
from app.models.cart import Cart, CartItem
from app.schemas.cart import CartItemCreate, CartItemUpdate, CartResponse

router = APIRouter()

@router.get("/", response_model=CartResponse)
async def view_cart(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Cart)
        .options(selectinload(Cart.items))
        .where(Cart.user_id == current_user.id)
    )
    cart = result.scalars().first()
    if not cart:
        raise HTTPException(status_code=404, detail="Cart not found")
    return cart

@router.post("/items", response_model=CartResponse, status_code=status.HTTP_201_CREATED)
async def add_item(
    item_in: CartItemCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    # Verify stock and variant existence
    variant_result = await db.execute(select(ProductVariant).where(ProductVariant.id == item_in.variant_id))
    variant = variant_result.scalars().first()
    
    if not variant or not variant.is_available:
        raise HTTPException(status_code=404, detail="Product variant not found or unavailable")
    if variant.stock_quantity < item_in.quantity:
        raise HTTPException(status_code=400, detail="Insufficient stock")
        
    # Get current cart
    cart_result = await db.execute(select(Cart).where(Cart.user_id == current_user.id))
    cart = cart_result.scalars().first()
    
    if not cart:
        raise HTTPException(status_code=404, detail="Cart not found")

    # Check if item exists in cart already
    existing_item_query = select(CartItem).where(
        CartItem.cart_id == cart.id,
        CartItem.variant_id == item_in.variant_id
    )
    existing_item_result = await db.execute(existing_item_query)
    existing_item = existing_item_result.scalars().first()
    
    if existing_item:
        if variant.stock_quantity < (existing_item.quantity + item_in.quantity):
            raise HTTPException(status_code=400, detail="Insufficient stock for additional quantity")
        existing_item.quantity += item_in.quantity
    else:
        new_item = CartItem(
            cart_id=cart.id,
            product_id=item_in.product_id,
            variant_id=item_in.variant_id,
            quantity=item_in.quantity
        )
        db.add(new_item)

    await db.commit()
    
    # Refresh cart
    refreshed = await db.execute(select(Cart).options(selectinload(Cart.items)).where(Cart.id == cart.id))
    return refreshed.scalars().first()

@router.patch("/items/{item_id}", response_model=CartResponse)
async def update_item_quantity(
    item_id: UUID,
    item_update: CartItemUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    cart_result = await db.execute(select(Cart).where(Cart.user_id == current_user.id))
    cart = cart_result.scalars().first()

    item_result = await db.execute(select(CartItem).where(CartItem.id == item_id, CartItem.cart_id == cart.id))
    item = item_result.scalars().first()

    if not item:
        raise HTTPException(status_code=404, detail="Cart item not found")

    if item_update.quantity <= 0:
        await db.delete(item)
    else:
        # Check stock again
        variant_result = await db.execute(select(ProductVariant).where(ProductVariant.id == item.variant_id))
        variant = variant_result.scalars().first()
        if not variant or variant.stock_quantity < item_update.quantity:
             raise HTTPException(status_code=400, detail="Insufficient stock")
        item.quantity = item_update.quantity

    await db.commit()
    refreshed = await db.execute(select(Cart).options(selectinload(Cart.items)).where(Cart.id == cart.id))
    return refreshed.scalars().first()

@router.delete("/items/{item_id}", response_model=CartResponse)
async def remove_item(
    item_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    cart_result = await db.execute(select(Cart).where(Cart.user_id == current_user.id))
    cart = cart_result.scalars().first()

    item_result = await db.execute(select(CartItem).where(CartItem.id == item_id, CartItem.cart_id == cart.id))
    item = item_result.scalars().first()
    
    if item:
        await db.delete(item)
        await db.commit()
        
    refreshed = await db.execute(select(Cart).options(selectinload(Cart.items)).where(Cart.id == cart.id))
    return refreshed.scalars().first()

@router.delete("/", status_code=status.HTTP_204_NO_CONTENT)
async def clear_cart(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    cart_result = await db.execute(select(Cart).where(Cart.user_id == current_user.id))
    cart = cart_result.scalars().first()
    
    if cart:
        await db.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
        await db.commit()
    
    return None
