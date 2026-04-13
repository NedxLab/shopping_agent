import json
from typing import AsyncIterator, Dict, Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from redis.asyncio import Redis
from app.models.user import User
from app.models.chat import ChatSession, ChatMessage
from app.agent.intent.classifier import IntentClassifier
from app.agent.clarifier import Clarifier
from app.agent.rag.retriever import RAGRetriever
from app.agent.tools.registry import ToolRegistry
from app.agent.memory.session_memory import SessionMemory
from app.agent.memory.user_memory import UserMemory
from app.agent.prompts.system_prompt import build_system_prompt
from app.core.config import settings
import httpx

from app.agent.context import AgentContext

SEARCH_INTENTS = {
    "search_products",
    "apply_filter",
    "get_recommendations",
    "compare_products",
}

class AgentOrchestrator:
    """
    Central controller for the AI shopping agent.
    
    Coordinates: intent classification → clarification → tool execution
    → RAG retrieval → response generation → memory persistence.
    
    This class must remain stateless between requests. All state is
    loaded from Redis/Postgres at the start of each call.
    """
    
    def __init__(
        self,
        db: AsyncSession,
        redis: Redis,
        user: User,
        session_id: str,
    ):
        self.db = db
        self.redis = redis
        self.user = user
        self.session_id = session_id
        self.session_memory = SessionMemory(redis, session_id)
        self.user_memory = UserMemory(db, user.id)
        self.classifier = IntentClassifier()
        self.clarifier = Clarifier()
        self.tool_registry = ToolRegistry(db=db, user=user)
        self.retriever = RAGRetriever(db=db)
    
    async def handle_message(
        self, 
        user_message: str
    ) -> AsyncIterator[str]:
        """
        Main agent entry point. Accepts user message, yields response tokens.
        This is an async generator for streaming.
        """
        # Step 1: Load memory
        history = await self.session_memory.load_history()
        preferences = await self.user_memory.load_preferences()
        
        # Step 2: Build context object
        context = AgentContext(
            user=self.user,
            history=history,
            preferences=preferences,
            current_message=user_message,
        )

        pending_intent = await self.session_memory.load_pending_intent()
        if pending_intent:
            followup_intent = await self.classifier.classify(
                message=user_message,
                context=context,
            )
            if self._should_continue_pending(pending_intent, followup_intent):
                intent_result = self._merge_intent_results(pending_intent, followup_intent)
            else:
                await self.session_memory.clear_pending_intent()
                await self.session_memory.reset_clarify_count()
                intent_result = followup_intent
        else:
            intent_result = await self.classifier.classify(
                message=user_message,
                context=context,
            )
        
        # Step 4: Check for clarification need
        clarification = self.clarifier.check(intent_result, context)
        if clarification.needs_clarification:
            clarify_count = await self.session_memory.increment_clarify_count()
            if clarify_count > settings.AGENT_MAX_CLARIFICATION_TURNS:
                await self.session_memory.clear_pending_intent()
                await self.session_memory.reset_clarify_count()
            else:
                await self.session_memory.store_pending_intent(intent_result)
                response = clarification.question
                await self._save_turn(user_message, response, intent_result, clear_pending=False)
                yield response
                return

        # Step 5: Execute tool
        tool_result = await self.tool_registry.execute(
            intent=intent_result.get("intent"),
            entities=intent_result.get("entities", {}),
        )

        # Step 6: RAG result for search intents
        rag_result = None
        if intent_result.get("intent") in SEARCH_INTENTS:
            rag_result = await self.retriever.search(
                query=user_message,
                filters=intent_result.get("entities", {}),
            )

        # Step 7: Generate response (streaming)
        full_response = ""
        async for token in self._generate_response(
            context=context,
            tool_result=tool_result,
            rag_result=rag_result,
        ):
            full_response += token
            yield token

        # Step 8: Save memory
        await self._save_turn(user_message, full_response, intent_result)
        await self.user_memory.update_from_entities(intent_result.get("entities", {}))

    def _should_continue_pending(
        self,
        pending_intent: Dict[str, Any],
        followup_intent: Dict[str, Any],
    ) -> bool:
        """
        Decide whether a follow-up message should be merged into a pending intent.
        """
        if followup_intent.get("intent") == pending_intent.get("intent"):
            return True

        confidence = float(followup_intent.get("confidence", 0.0))
        if confidence < 0.75:
            return True

        return False

    def _merge_intent_results(
        self,
        pending_intent: Dict[str, Any],
        followup_intent: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Merge entities from the pending and follow-up intent results.
        """
        merged_entities = {**pending_intent.get("entities", {}), **followup_intent.get("entities", {})}
        missing = list({*(pending_intent.get("missing_required_entities", [])), *(followup_intent.get("missing_required_entities", []))})

        return {
            "intent": pending_intent.get("intent"),
            "confidence": max(
                float(pending_intent.get("confidence", 0.0)),
                float(followup_intent.get("confidence", 0.0)),
            ),
            "entities": merged_entities,
            "missing_required_entities": missing,
            "reasoning": pending_intent.get("reasoning", "Merged follow-up information."),
        }

    async def _generate_response(
        self,
        context: AgentContext,
        tool_result: Dict[str, Any],
        rag_result: Optional[Dict[str, Any]] = None,
    ) -> AsyncIterator[str]:
        """
        Generate response using Ollama, streaming tokens back.
        """
        system_prompt = build_system_prompt(context.user, context.preferences, context.history)
        
        prompt_parts = [
            f"Given the user's message: \"{context.current_message}\"",
            "",
            f"Tool result: {json.dumps(tool_result)}",
        ]
        if rag_result:
            prompt_parts.append("")
            prompt_parts.append(f"RAG result: {json.dumps(rag_result)}")
        prompt_parts.append("")
        prompt_parts.append("Generate a helpful, friendly response. Keep it concise but informative.")
        prompt = "\n".join(prompt_parts)
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(
                    f"{settings.OLLAMA_BASE_URL}/api/generate",
                    json={
                        "model": settings.OLLAMA_MODEL,
                        "prompt": prompt,
                        "system": system_prompt,
                        "stream": True,
                    },
                    timeout=settings.OLLAMA_TIMEOUT_SECONDS,
                )
                response.raise_for_status()
                
                async for line in response.aiter_lines():
                    if line.strip():
                        try:
                            data = json.loads(line)
                            if "response" in data:
                                yield data["response"]
                            if data.get("done", False):
                                break
                        except json.JSONDecodeError:
                            continue
                            
            except Exception as e:
                # Fallback response
                yield "I'm having trouble processing that right now. You can still browse products and manage your cart using the regular interface."
    
    async def _save_turn(
        self,
        user_message: str,
        assistant_response: str,
        intent_result: Dict[str, Any],
        clear_pending: bool = True,
    ):
        """
        Save the conversation turn to memory and persist it in the database.
        """
        await self.session_memory.append_turn(
            user_message=user_message,
            assistant_message=assistant_response,
            intent=intent_result.get("intent"),
        )

        if clear_pending:
            await self.session_memory.clear_pending_intent()
            await self.session_memory.reset_clarify_count()

        session_result = await self.db.execute(
            select(ChatSession).where(
                ChatSession.id == self.session_id,
                ChatSession.user_id == self.user.id,
            )
        )
        chat_session = session_result.scalar_one_or_none()
        if not chat_session:
            chat_session = ChatSession(
                id=self.session_id,
                user_id=self.user.id,
                title=user_message[:255] or "AI shopping chat",
            )
            self.db.add(chat_session)
            await self.db.commit()
            await self.db.refresh(chat_session)

        user_message_record = ChatMessage(
            session_id=chat_session.id,
            role="user",
            content=user_message,
            intent=intent_result.get("intent"),
        )
        assistant_message_record = ChatMessage(
            session_id=chat_session.id,
            role="assistant",
            content=assistant_response,
        )
        self.db.add_all([user_message_record, assistant_message_record])
        await self.db.commit()

