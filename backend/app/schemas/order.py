from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime

class OrderItemResponse(BaseModel):
    id: UUID
    product_id: UUID
    variant_id: UUID
    quantity: int
    unit_price: float
    product_name: str

    class Config:
        from_attributes = True

class OrderResponse(BaseModel):
    id: UUID
    user_id: UUID
    status: str
    total_amount: float
    stripe_session_id: Optional[str] = None
    shipping_address: Optional[Dict[str, Any]] = None
    created_at: datetime
    items: List[OrderItemResponse] = []

    class Config:
        from_attributes = True

class CheckoutSessionResponse(BaseModel):
    checkout_url: str
    session_id: str
