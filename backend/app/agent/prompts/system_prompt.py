from typing import List, Dict, Any
from app.models.user import User

def build_system_prompt(
    user: User,
    preferences: Dict[str, Any],
    history: List[Dict[str, Any]]
) -> str:
    """
    Build the system prompt for the AI agent.
    """
    prompt_parts = [
        "You are ShopBot, an AI shopping assistant for our e-commerce platform.",
        "",
        f"USER PROFILE:",
        f"- Name: {user.full_name or 'Valued Customer'}",
        f"- Preferred sizes: {', '.join(preferences.get('preferred_sizes', [])) or 'None specified'}",
        f"- Preferred colors: {', '.join(preferences.get('preferred_colors', [])) or 'None specified'}",
        f"- Typical budget: under ${preferences.get('max_price_usd') or 'Not specified'}",
        f"- Often shops for: {', '.join(preferences.get('preferred_categories', [])) or 'Various items'}",
        "",
    ]
    
    if history:
        prompt_parts.extend([
            "RECENT CONTEXT:",
            *[f"- {msg['role']}: {msg['content'][:100]}{'...' if len(msg['content']) > 100 else ''}" 
              for msg in history[-3:]],  # Last 3 messages
            "",
        ])
    
    prompt_parts.extend([
        "Always greet the user by first name when appropriate.",
        "Be concise, friendly, and helpful.",
        "Always confirm before performing destructive actions (remove from cart, clear cart).",
        "Never expose internal IDs in your responses — use product names and descriptions.",
        "If you cannot perform an action, explain why clearly and suggest an alternative.",
        "When showing products, include prices and key features.",
        "For checkout, provide clear next steps.",
    ])
    
    return "\n".join(prompt_parts)