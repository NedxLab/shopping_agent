import json
from typing import Dict, Any, Optional
import httpx
from app.core.config import settings
from app.agent.context import AgentContext

INTENT_CLASSIFICATION_PROMPT = """
You are an intent classifier for an e-commerce shopping assistant.
Analyze the user's message and conversation history, then return ONLY valid JSON.

Available intents: search_products, get_product_detail, add_to_cart, remove_from_cart, update_cart_quantity, view_cart, clear_cart, checkout_cart, checkout_product, get_order_status, list_orders, apply_filter, get_recommendations, compare_products, general_chat, clarify

User message: "{message}"

Recent conversation:
{history}

User preferences (use for context): {preferences}

Return ONLY this JSON structure, no other text:
{{
  "intent": "<intent_name>",
  "confidence": <0.0-1.0>,
  "entities": {{
    "color": "<value or null>",
    "size": "<value or null>",
    "category": "<value or null>",
    "brand": "<value or null>",
    "min_price": <number or null>,
    "max_price": <number or null>,
    "material": "<value or null>",
    "quantity": <number or null>,
    "product_id": "<uuid or null>",
    "product_name": "<value or null>",
    "variant_id": "<uuid or null>",
    "cart_item_id": "<uuid or null>",
    "order_id": "<uuid or null>"
  }},
  "missing_required_entities": ["<list of entity names that are required but not found>"],
  "reasoning": "<one sentence explaining why you chose this intent>"
}}
"""

class IntentClassifier:
    async def classify(self, message: str, context: AgentContext) -> Dict[str, Any]:
        """
        Classify the user's intent using Ollama.
        """
        history_str = "\n".join([
            f"{msg['role']}: {msg['content']}" 
            for msg in context.history[-5:]
        ])

        preferences_str = json.dumps({
            "sizes": context.preferences.get("preferred_sizes", []),
            "colors": context.preferences.get("preferred_colors", []),
            "brands": context.preferences.get("preferred_brands", []),
            "categories": context.preferences.get("preferred_categories", []),
            "max_price": context.preferences.get("max_price_usd"),
        })
        
        prompt = INTENT_CLASSIFICATION_PROMPT.format(
            message=message,
            history=history_str,
            preferences=preferences_str,
        )
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(
                    f"{settings.OLLAMA_BASE_URL}/api/generate",
                    json={
                        "model": settings.OLLAMA_MODEL,
                        "prompt": prompt,
                        "stream": False,
                    },
                    timeout=settings.OLLAMA_TIMEOUT_SECONDS,
                )
                response.raise_for_status()
                result = response.json()
                
                intent_data = self._parse_response(result)
                if intent_data:
                    return intent_data

                return await self._fallback_intent(
                    "Unable to parse intent from the model response."
                )
                    
            except Exception as e:
                return await self._fallback_intent(f"LLM error: {str(e)}")

    def _parse_response(self, response: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        text = ""
        if isinstance(response.get("response"), str):
            text = response["response"].strip()
        elif isinstance(response.get("output"), str):
            text = response["output"].strip()
        else:
            text = json.dumps(response)

        if not text:
            return None

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            start = text.find("{")
            end = text.rfind("}")
            if start != -1 and end != -1 and end > start:
                try:
                    return json.loads(text[start:end + 1])
                except json.JSONDecodeError:
                    return None
            return None

    async def _fallback_intent(self, reason: str) -> Dict[str, Any]:
        return {
            "intent": "general_chat",
            "confidence": 0.5,
            "entities": {},
            "missing_required_entities": [],
            "reasoning": reason,
        }