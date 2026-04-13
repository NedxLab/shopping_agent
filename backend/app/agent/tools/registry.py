from typing import Dict, Any, Callable
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user import User

class ToolRegistry:
    """
    Registry of available tools that the agent can call.
    Maps intent names to async functions.
    """
    
    def __init__(self, db: AsyncSession, user: User):
        self.db = db
        self.user = user
        self.tools: Dict[str, Callable] = {}
        self._register_tools()
    
    def _register_tools(self):
        """Register all available tools."""
        # Import here to avoid circular imports
        from app.agent.tools.product_tools import search_products, get_product_detail
        from app.agent.tools.cart_tools import (
            add_to_cart, remove_from_cart, view_cart, 
            update_cart_quantity, clear_cart
        )
        from app.agent.tools.checkout_tools import generate_cart_checkout_url, generate_product_checkout_url
        from app.agent.tools.order_tools import get_order_status, list_orders
        
        self.tools = {
            "search_products": search_products,
            "get_product_detail": get_product_detail,
            "add_to_cart": add_to_cart,
            "remove_from_cart": remove_from_cart,
            "view_cart": view_cart,
            "update_cart_quantity": update_cart_quantity,
            "clear_cart": clear_cart,
            "checkout_cart": generate_cart_checkout_url,
            "checkout_product": generate_product_checkout_url,
            "get_order_status": get_order_status,
            "list_orders": list_orders,
        }
    
    async def execute(self, intent: str, entities: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the tool for the given intent with extracted entities.
        """
        tool_func = self.tools.get(intent)
        if not tool_func:
            return {"error": f"No tool found for intent: {intent}"}
        
        try:
            # Call the tool function with db, user, and entities
            result = await tool_func(self.db, self.user, **entities)
            return result
        except Exception as e:
            return {"error": f"Tool execution failed: {str(e)}"}