from pydantic import BaseModel
from typing import List, Optional
from uuid import UUID
from datetime import datetime

class ProductVariantBase(BaseModel):
    sku: str
    color: Optional[str] = None
    size: Optional[str] = None
    material: Optional[str] = None
    price_modifier: float = 0
    stock_quantity: int = 0
    is_available: bool = True

class ProductVariantResponse(ProductVariantBase):
    id: UUID
    product_id: UUID

    class Config:
        from_attributes = True

class ProductVariantCreate(ProductVariantBase):
    pass

class ProductBase(BaseModel):
    name: str
    description: Optional[str] = None
    slug: str
    category_id: Optional[UUID] = None
    brand: Optional[str] = None
    base_price: float
    is_active: bool = True
    images: List[str] = []
    tags: List[str] = []

class ProductResponse(ProductBase):
    id: UUID
    created_at: datetime
    variants: List[ProductVariantResponse] = []

    class Config:
        from_attributes = True

class ProductCreate(ProductBase):
    variants: List[ProductVariantCreate] = []

class ProductListResponse(BaseModel):
    items: List[ProductResponse]
    total: int
    page: int
    limit: int
    filterUrl: Optional[str] = None
