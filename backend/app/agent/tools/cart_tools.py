from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from app.models.user import User
from app.models.cart import Cart, CartItem
from app.models.product import Product, ProductVariant


def _serialize_cart_item(item: CartItem, product: Product, variant: ProductVariant) -> Dict[str, Any]:
    return {
        "id": str(item.id),
        "product_id": str(item.product_id),
        "variant_id": str(item.variant_id),
        "quantity": item.quantity,
        "product": {
            "id": str(product.id),
            "name": product.name,
            "brand": product.brand,
            "base_price": float(product.base_price),
            "images": product.images or [],
            "tags": product.tags or [],
        },
        "variant": {
            "id": str(variant.id),
            "sku": variant.sku,
            "color": variant.color,
            "size": variant.size,
            "material": variant.material,
            "price_modifier": float(variant.price_modifier),
            "stock_quantity": int(variant.stock_quantity),
            "is_available": variant.is_available,
        },
    }

async def add_to_cart(
    db: AsyncSession,
    user: User,
    product_id: str,
    variant_id: str,
    quantity: int = 1,
) -> Dict[str, Any]:
    """
    Adds item to cart. If variant already in cart, increments quantity.
    """
    # Get or create cart
    cart_result = await db.execute(select(Cart).where(Cart.user_id == user.id))
    cart = cart_result.scalar_one_or_none()
    if not cart:
        cart = Cart(user_id=user.id)
        db.add(cart)
        await db.commit()
        await db.refresh(cart)
    
    # Check if item already in cart
    item_result = await db.execute(
        select(CartItem).where(
            CartItem.cart_id == cart.id,
            CartItem.variant_id == variant_id
        )
    )
    item = item_result.scalar_one_or_none()
    
    if item:
        # Update quantity
        item.quantity += quantity
    else:
        # Add new item
        item = CartItem(
            cart_id=cart.id,
            product_id=product_id,
            variant_id=variant_id,
            quantity=quantity
        )
        db.add(item)
    
    await db.commit()
    await db.refresh(item)
    
    return {
        "cart_item": {
            "id": str(item.id),
            "product_id": str(item.product_id),
            "variant_id": str(item.variant_id),
            "quantity": item.quantity,
        },
        "message": f"Added {quantity} item(s) to cart"
    }

async def remove_from_cart(
    db: AsyncSession,
    user: User,
    cart_item_id: Optional[str] = None,
    product_name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Removes item from cart.
    """
    # Get cart
    cart_result = await db.execute(select(Cart).where(Cart.user_id == user.id))
    cart = cart_result.scalar_one_or_none()
    if not cart:
        return {"error": "Cart not found"}
    
    if cart_item_id:
        item_result = await db.execute(
            select(CartItem).where(
                CartItem.id == cart_item_id,
                CartItem.cart_id == cart.id
            )
        )
        item = item_result.scalar_one_or_none()
    elif product_name:
        # Find by product name
        item_result = await db.execute(
            select(CartItem).join(Product).where(
                CartItem.cart_id == cart.id,
                Product.name.ilike(f"%{product_name}%")
            )
        )
        item = item_result.scalar_one_or_none()
    else:
        return {"error": "cart_item_id or product_name required"}
    
    if not item:
        return {"error": "Item not found in cart"}
    
    await db.delete(item)
    await db.commit()
    
    return {"message": f"Removed {item.quantity} x {item.product.name} from cart"}

async def view_cart(db: AsyncSession, user: User) -> Dict[str, Any]:
    """
    Returns full cart contents.
    """
    cart_result = await db.execute(
        select(Cart).where(Cart.user_id == user.id)
    )
    cart = cart_result.scalar_one_or_none()
    
    if not cart:
        return {"items": [], "total": 0, "item_count": 0}
    
    items_result = await db.execute(
        select(CartItem, Product, ProductVariant)
        .join(Product, CartItem.product_id == Product.id)
        .join(ProductVariant, CartItem.variant_id == ProductVariant.id)
        .where(CartItem.cart_id == cart.id)
    )
    
    items = []
    total = 0
    for item, product, variant in items_result:
        item_total = (product.base_price + variant.price_modifier) * item.quantity
        total += item_total
        items.append({
            "id": str(item.id),
            "product": {
                "id": str(product.id),
                "name": product.name,
                "brand": product.brand,
                "base_price": float(product.base_price),
                "images": product.images or [],
                "tags": product.tags or [],
            },
            "variant": {
                "id": str(variant.id),
                "sku": variant.sku,
                "color": variant.color,
                "size": variant.size,
                "material": variant.material,
                "price_modifier": float(variant.price_modifier),
                "stock_quantity": int(variant.stock_quantity),
                "is_available": variant.is_available,
            },
            "quantity": item.quantity,
            "unit_price": float(product.base_price + variant.price_modifier),
            "total_price": float(item_total),
        })
    
    return {
        "items": items,
        "total": total,
        "item_count": len(items),
    }

async def update_cart_quantity(
    db: AsyncSession,
    user: User,
    cart_item_id: str,
    quantity: int,
) -> Dict[str, Any]:
    """
    Updates quantity. If quantity=0, removes item.
    """
    cart_result = await db.execute(select(Cart).where(Cart.user_id == user.id))
    cart = cart_result.scalar_one_or_none()
    if not cart:
        return {"error": "Cart not found"}
    
    item_result = await db.execute(
        select(CartItem).where(
            CartItem.id == cart_item_id,
            CartItem.cart_id == cart.id
        )
    )
    item = item_result.scalar_one_or_none()
    
    if not item:
        return {"error": "Item not found in cart"}
    
    if quantity <= 0:
        await db.delete(item)
        message = "Removed item from cart"
    else:
        item.quantity = quantity
        message = f"Updated quantity to {quantity}"
    
    await db.commit()
    
    return {"message": message}

async def clear_cart(db: AsyncSession, user: User) -> Dict[str, Any]:
    """
    Deletes all cart items.
    """
    cart_result = await db.execute(select(Cart).where(Cart.user_id == user.id))
    cart = cart_result.scalar_one_or_none()
    if not cart:
        return {"message": "Cart is already empty"}
    
    await db.execute(
        delete(CartItem).where(CartItem.cart_id == cart.id)
    )
    await db.commit()
    
    return {"message": "Cart cleared"}