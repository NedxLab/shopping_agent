from typing import Dict, Any, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from app.models.preference import UserPreference
from app.models.user import User

class UserMemory:
    """
    Manages long-term user preferences in PostgreSQL.
    """
    
    def __init__(self, db: AsyncSession, user_id: str):
        self.db = db
        self.user_id = user_id
    
    async def load_preferences(self) -> Dict[str, Any]:
        """
        Load user preferences from database.
        """
        result = await self.db.execute(
            select(UserPreference).where(UserPreference.user_id == self.user_id)
        )
        prefs = result.scalar_one_or_none()
        
        if not prefs:
            # Create default preferences
            prefs = UserPreference(user_id=self.user_id)
            self.db.add(prefs)
            await self.db.commit()
            await self.db.refresh(prefs)
        
        return {
            "preferred_sizes": prefs.preferred_sizes or [],
            "preferred_brands": prefs.preferred_brands or [],
            "preferred_colors": prefs.preferred_colors or [],
            "max_price_usd": float(prefs.max_price_usd) if prefs.max_price_usd else None,
            "preferred_categories": prefs.preferred_categories or [],
            "last_search_queries": prefs.last_search_queries or [],
        }
    
    async def update_from_entities(self, entities: Dict[str, Any]):
        """
        Update preferences based on extracted entities.
        """
        prefs = await self.load_preferences()
        
        updates = {}
        
        # Update preferences
        if entities.get("size"):
            sizes = prefs["preferred_sizes"]
            if entities["size"] not in sizes:
                sizes.append(entities["size"])
                updates["preferred_sizes"] = sizes[-5:]  # Keep last 5
        
        if entities.get("color"):
            colors = prefs["preferred_colors"]
            if entities["color"] not in colors:
                colors.append(entities["color"])
                updates["preferred_colors"] = colors[-5:]
        
        if entities.get("brand"):
            brands = prefs["preferred_brands"]
            if entities["brand"] not in brands:
                brands.append(entities["brand"])
                updates["preferred_brands"] = brands[-5:]
        
        if entities.get("category"):
            categories = prefs["preferred_categories"]
            if entities["category"] not in categories:
                categories.append(entities["category"])
                updates["preferred_categories"] = categories[-5:]
        
        if entities.get("max_price"):
            updates["max_price_usd"] = entities["max_price"]
        
        # Update last search queries (placeholder - would need the actual query)
        
        if updates:
            await self.db.execute(
                update(UserPreference)
                .where(UserPreference.user_id == self.user_id)
                .values(**updates)
            )
            await self.db.commit()