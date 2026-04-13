import asyncio
import sys
import os
from sqlalchemy import text

# Add the 'backend' dir to the Python path to import app modules correctly.
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from app.core.database import engine, AsyncSessionLocal
from app.models.base import Base
from app.models.user import User
from app.models.product import Category, Product, ProductVariant
from app.core.security import get_password_hash

async def seed_database():
    import logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)

    # Ensure pgvector extension exists
    async with engine.begin() as conn:
        logger.info("Creating pgvector extension if it doesn't exist...")
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))

    async with engine.begin() as conn:
        logger.info("Dropping all existing tables...")
        await conn.run_sync(Base.metadata.drop_all)
        
        logger.info("Creating all metadata tables...")
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        try:
            logger.info("Seeding user...")
            test_user = User(
                email="test@example.com",
                hashed_password=get_password_hash("password123"),
                full_name="Tester McTestFace",
                is_active=True,
                role="admin"
            )
            session.add(test_user)
            await session.flush()
            
            # create auto cart
            from app.models.cart import Cart
            session.add(Cart(user_id=test_user.id))
            
            logger.info("Seeding category...")
            apparel_cat = Category(
                name="Apparel",
                slug="apparel"
            )
            session.add(apparel_cat)
            await session.flush() # flush to get the id
            
            logger.info("Seeding products & variants...")
            prod1 = Product(
                name="AI Developer Hoodie",
                description="A sleek, dark-mode inspired hoodie designed for coding efficiently.",
                slug="ai-developer-hoodie",
                category_id=apparel_cat.id,
                brand="NextGenCoders",
                base_price=59.99,
                is_active=True,
                images=["https://placehold.co/400x400/png?text=Hoodie"],
                tags=["clothing", "hoodie", "developer", "black"]
            )
            session.add(prod1)
            await session.flush()
            
            variant1 = ProductVariant(
                product_id=prod1.id,
                sku="HOOD-DEV-BLK-L",
                color="Black",
                size="L",
                material="Cotton",
                price_modifier=0,
                stock_quantity=100
            )
            session.add(variant1)

            # Insert more products
            for i in range(2, 6):
                prod = Product(
                    name=f"Smart Sneaker - Edition {i}",
                    description=f"Automated lacing mechanism Edition {i}.",
                    slug=f"smart-sneaker-{i}",
                    category_id=apparel_cat.id,
                    brand="StepAI",
                    base_price=120.00 + (i * 10),
                    is_active=True,
                    images=[f"https://placehold.co/400x400/png?text=Sneaker+{i}"],
                    tags=["sneaker", "shoes", "smart"]
                )
                session.add(prod)
                await session.flush()
                
                variant = ProductVariant(
                    product_id=prod.id,
                    sku=f"SNEAK-{i}-M-BLU",
                    color="Blue",
                    size="M",
                    material="Synthetic",
                    price_modifier=0,
                    stock_quantity=50
                )
                session.add(variant)

            await session.commit()
            logger.info("Database seeding completed securely!")
            
        except Exception as e:
            await session.rollback()
            logger.error(f"Seeding failed: {e}")
            raise e
        finally:
            await session.close()
            await engine.dispose()

if __name__ == "__main__":
    asyncio.run(seed_database())
