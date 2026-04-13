from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, and_, func
from app.models.user import User
from app.models.product import Product, ProductVariant


def _serialize_product(product: Product) -> Dict[str, Any]:
    return {
        "id": str(product.id),
        "name": product.name,
        "description": product.description,
        "slug": product.slug,
        "category_id": str(product.category_id) if product.category_id else None,
        "brand": product.brand,
        "base_price": float(product.base_price),
        "is_active": product.is_active,
        "images": product.images or [],
        "tags": product.tags or [],
    }


def _serialize_variant(variant: ProductVariant) -> Dict[str, Any]:
    return {
        "id": str(variant.id),
        "sku": variant.sku,
        "color": variant.color,
        "size": variant.size,
        "material": variant.material,
        "price_modifier": float(variant.price_modifier),
        "stock_quantity": int(variant.stock_quantity),
        "is_available": variant.is_available,
    }

async def search_products(
    db: AsyncSession,
    user: User,
    query: Optional[str] = None,
    color: Optional[str] = None,
    size: Optional[str] = None,
    category: Optional[str] = None,
    brand: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    material: Optional[str] = None,
    page: int = 1,
    limit: int = 12,
) -> Dict[str, Any]:
    """
    Searches products via SQL filters.
    Returns: list of products + total count
    """
    # Build query
    stmt = select(Product).where(Product.is_active == True)
    
    # Add filters
    if category:
        stmt = stmt.where(Product.category.has(name=category))
    if brand:
        stmt = stmt.where(Product.brand == brand)
    if min_price is not None:
        stmt = stmt.where(Product.base_price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Product.base_price <= max_price)
    
    # Text search on name, description, tags
    if query:
        search_term = f"%{query}%"
        stmt = stmt.where(
            or_(
                Product.name.ilike(search_term),
                Product.description.ilike(search_term),
                func.array_to_string(Product.tags, ' ').ilike(search_term)
            )
        )
    
    # Filter by variant attributes
    variant_conditions = []
    if color or size or material:
        if color:
            variant_conditions.append(ProductVariant.color == color)
        if size:
            variant_conditions.append(ProductVariant.size == size)
        if material:
            variant_conditions.append(ProductVariant.material == material)
        
        if variant_conditions:
            stmt = stmt.join(ProductVariant).where(
                and_(*variant_conditions, ProductVariant.is_available == True)
            )
    
    # Pagination
    offset = (page - 1) * limit
    stmt = stmt.offset(offset).limit(limit)
    
    result = await db.execute(stmt)
    products = result.scalars().all()

    count_stmt = select(func.count()).select_from(Product)
    if category:
        count_stmt = count_stmt.where(Product.category.has(name=category))
    if brand:
        count_stmt = count_stmt.where(Product.brand == brand)
    if min_price is not None:
        count_stmt = count_stmt.where(Product.base_price >= min_price)
    if max_price is not None:
        count_stmt = count_stmt.where(Product.base_price <= max_price)
    if query:
        search_term = f"%{query}%"
        count_stmt = count_stmt.where(
            or_(
                Product.name.ilike(search_term),
                Product.description.ilike(search_term),
                func.array_to_string(Product.tags, ' ').ilike(search_term)
            )
        )
    if variant_conditions:
        count_stmt = count_stmt.join(ProductVariant).where(
            and_(*variant_conditions, ProductVariant.is_available == True)
        )

    total_result = await db.execute(count_stmt)
    total = total_result.scalar()
    
    return {
        "products": [_serialize_product(product) for product in products],
        "total": total,
        "page": page,
        "limit": limit,
    }

async def get_product_detail(
    db: AsyncSession,
    user: User,
    product_id: Optional[str] = None,
    product_name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Fetches full product detail including all variants.
    """
    if product_id:
        stmt = select(Product).where(Product.id == product_id, Product.is_active == True)
    elif product_name:
        # Fuzzy search by name
        search_term = f"%{product_name}%"
        stmt = select(Product).where(
            Product.name.ilike(search_term),
            Product.is_active == True
        )
    else:
        return {"error": "Either product_id or product_name required"}
    
    result = await db.execute(stmt)
    product = result.scalar_one_or_none()
    
    if not product:
        return {"error": "Product not found"}
    
    return {
        "product": _serialize_product(product),
        "variants": [_serialize_variant(variant) for variant in product.variants],
    }