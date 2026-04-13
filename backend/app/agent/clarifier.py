from typing import Dict, Any, NamedTuple
from app.agent.context import AgentContext

class ClarificationResult(NamedTuple):
    needs_clarification: bool
    question: str = ""

# Required entities per intent
REQUIRED_ENTITIES = {
    "add_to_cart": ["product_id", "variant_id"],
    "checkout_product": ["product_id", "variant_id"],
    "remove_from_cart": ["cart_item_id"],
    "update_cart_quantity": ["cart_item_id", "quantity"],
    "get_product_detail": ["product_id"],
    "get_order_status": ["order_id"],
}

# Clarification questions per missing entity
CLARIFICATION_QUESTIONS = {
    "variant_id": "Which size and color would you like?",
    "quantity": "How many would you like to add?",
    "product_id": "Could you tell me which specific product you mean? I can search for it.",
    "order_id": "Which order are you asking about? I can look up your most recent one if you like.",
    "cart_item_id": "Which item in your cart would you like to modify?",
}

class Clarifier:
    def check(self, intent_result: Dict[str, Any], context: AgentContext) -> ClarificationResult:
        """
        Check if we have all required entities for the intent.
        If not, return a clarification question.
        """
        intent = intent_result.get("intent")
        entities = intent_result.get("entities", {})
        missing = intent_result.get("missing_required_entities", [])
        
        # If the classifier explicitly requests clarification, honor it.
        if intent == "clarify":
            question = CLARIFICATION_QUESTIONS.get(
                missing[0] if missing else "product_id",
                "I need a bit more information to continue. Can you help me with that?"
            )
            return ClarificationResult(needs_clarification=True, question=question)
        
        # Check required entities
        required = REQUIRED_ENTITIES.get(intent, [])
        for entity in required:
            if entity not in entities or entities[entity] is None:
                if entity not in missing:
                    missing.append(entity)
        
        if missing:
            # Generate question for first missing entity
            question = CLARIFICATION_QUESTIONS.get(
                missing[0], 
                f"I need more information about {missing[0]}. Can you provide that?"
            )
            return ClarificationResult(needs_clarification=True, question=question)
        
        return ClarificationResult(needs_clarification=False)