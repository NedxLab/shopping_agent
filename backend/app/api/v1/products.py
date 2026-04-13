from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from typing import Optional
from app.api.deps import get_current_user, get_current_seller
from app.core.database import get_db
from app.models.user import User
from app.models.product import Product, ProductVariant
from app.schemas.product import ProductListResponse, ProductResponse, ProductCreate

router = APIRouter()

@router.get("/", response_model=ProductListResponse)
async def list_products(
    page: int = Query(1, ge=1),
    limit: int = Query(12, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    skip = (page - 1) * limit
    
    # Get actual total count from DB
    count_query = select(func.count(Product.id)).where(Product.is_active == True)
    total_result = await db.execute(count_query)
    total_count = total_result.scalar_one()
    
    # Retrieve paginated items
    result = await db.execute(
        select(Product)
        .options(selectinload(Product.variants))
        .where(Product.is_active == True)
        .offset(skip)
        .limit(limit)
    )
    products = result.scalars().all()
    
    return ProductListResponse(
        items=products,
        total=total_count,
        page=page,
        limit=limit,
        filterUrl=None
    )

@router.post("/", response_model=ProductResponse, status_code=201)
async def create_product(
    product_in: ProductCreate,
    db: AsyncSession = Depends(get_db),
    current_seller: User = Depends(get_current_seller)
):
    """
    Create a new product with optional variants.
    Requires authentication via seller or admin.
    """
    # Convert Pydantic object to dict, exclude variants for separate insertion
    product_data = product_in.model_dump(exclude={"variants"})
    db_product = Product(**product_data)
    
    # Process and append variants
    for variant_in in product_in.variants:
        variant_data = variant_in.model_dump()
        db_variant = ProductVariant(**variant_data)
        db_product.variants.append(db_variant)
        
    db.add(db_product)
    await db.commit()
    await db.refresh(db_product)
    
    # Ensure variants are loaded on the returned object
    result = await db.execute(
        select(Product)
        .options(selectinload(Product.variants))
        .where(Product.id == db_product.id)
    )
    return result.scalars().one()
