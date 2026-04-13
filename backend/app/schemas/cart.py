from pydantic import BaseModel
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from app.schemas.product import ProductResponse, ProductVariantResponse

class CartItemBase(BaseModel):
    product_id: UUID
    variant_id: UUID
    quantity: int = 1

class CartItemCreate(CartItemBase):
    pass

class CartItemUpdate(BaseModel):
    quantity: int

class CartItemResponse(CartItemBase):
    id: UUID
    cart_id: UUID
    added_at: datetime
    
    class Config:
        from_attributes = True

class CartResponse(BaseModel):
    id: UUID
    user_id: UUID
    items: List[CartItemResponse] = []
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class CartTotalResponse(BaseModel):
    cart: CartResponse
    total_amount: float
    item_count: int
