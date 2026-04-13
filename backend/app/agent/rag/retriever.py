import asyncio
from typing import Any, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, func
from app.core.config import settings
from app.models.product import Product, ProductVariant
from sentence_transformers import SentenceTransformer

class RAGRetriever:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.model = SentenceTransformer(settings.EMBEDDING_MODEL)

    async def _embed(self, text: str) -> list[float]:
        vector = await asyncio.to_thread(
            self.model.encode,
            text,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return vector.tolist()

    async def search(
        self,
        query: str,
        filters: Dict[str, Any],
        top_k: int = 8,
    ) -> Dict[str, Any]:
        """
        Runs a pgvector similarity search and falls back to keyword search.
        """
        if not query or not query.strip():
            return await self._trending(filters, top_k)

        vector = await self._embed(query)
        similarity_expr = Product.embedding.op("<=>")(vector)

        stmt = select(Product).where(Product.is_active == True)

        category = filters.get("category")
        brand = filters.get("brand")
        min_price = filters.get("min_price")
        max_price = filters.get("max_price")

        if category:
            stmt = stmt.where(Product.category.has(name=category))
        if brand:
            stmt = stmt.where(Product.brand == brand)
        if min_price is not None:
            stmt = stmt.where(Product.base_price >= min_price)
        if max_price is not None:
            stmt = stmt.where(Product.base_price <= max_price)

        # Prefer vector similarity but enforce price/category filters.
        stmt = stmt.where(similarity_expr < 0.7)
        stmt = stmt.order_by(similarity_expr).limit(top_k)

        result = await self.db.execute(stmt)
        products = result.scalars().all()

        if not products:
            return await self._keyword_search(query, filters, top_k)

        return {
            "items": [self._serialize_product(product) for product in products],
            "source": "vector_search",
        }

    async def _keyword_search(
        self,
        query: str,
        filters: Dict[str, Any],
        top_k: int,
    ) -> Dict[str, Any]:
        search_term = f"%{query}%"
        stmt = select(Product).where(
            Product.is_active == True,
            or_(
                Product.name.ilike(search_term),
                Product.description.ilike(search_term),
                func.array_to_string(Product.tags, " ").ilike(search_term),
            ),
        )

        category = filters.get("category")
        brand = filters.get("brand")
        min_price = filters.get("min_price")
        max_price = filters.get("max_price")

        if category:
            stmt = stmt.where(Product.category.has(name=category))
        if brand:
            stmt = stmt.where(Product.brand == brand)
        if min_price is not None:
            stmt = stmt.where(Product.base_price >= min_price)
        if max_price is not None:
            stmt = stmt.where(Product.base_price <= max_price)

        stmt = stmt.limit(top_k)
        result = await self.db.execute(stmt)
        products = result.scalars().all()
        return {
            "items": [self._serialize_product(product) for product in products],
            "source": "keyword_search",
        }

    async def _trending(self, filters: Dict[str, Any], top_k: int) -> Dict[str, Any]:
        stmt = select(Product).where(Product.is_active == True)
        category = filters.get("category")
        brand = filters.get("brand")
        min_price = filters.get("min_price")
        max_price = filters.get("max_price")

        if category:
            stmt = stmt.where(Product.category.has(name=category))
        if brand:
            stmt = stmt.where(Product.brand == brand)
        if min_price is not None:
            stmt = stmt.where(Product.base_price >= min_price)
        if max_price is not None:
            stmt = stmt.where(Product.base_price <= max_price)

        stmt = stmt.limit(top_k)
        result = await self.db.execute(stmt)
        products = result.scalars().all()
        return {
            "items": [self._serialize_product(product) for product in products],
            "source": "trending",
        }

    def _serialize_product(self, product: Product) -> Dict[str, Any]:
        return {
            "id": str(product.id),
            "name": product.name,
            "brand": product.brand,
            "category_id": str(product.category_id) if product.category_id else None,
            "base_price": float(product.base_price),
            "images": product.images,
            "tags": product.tags,
        }
