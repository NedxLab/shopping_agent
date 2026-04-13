import json
from typing import List, Dict, Any, Optional
from redis.asyncio import Redis
from app.core.config import settings

class SessionMemory:
    """
    Manages short-term conversation memory in Redis.
    """
    
    def __init__(self, redis: Redis, session_id: str):
        self.redis = redis
        self.session_id = session_id
        self.history_key = f"chat:{session_id}:history"
        self.pending_key = f"chat:{session_id}:pending_intent"
        self.clarify_count_key = f"chat:{session_id}:clarify_count"

    async def load_history(self) -> List[Dict[str, Any]]:
        """
        Load last N messages from Redis.
        """
        data = await self.redis.get(self.history_key)
        if data:
            return json.loads(data)
        return []
    
    async def append_turn(
        self,
        user_message: str,
        assistant_message: str,
        intent: Optional[str] = None,
    ):
        """
        Append a conversation turn to history.
        """
        history = await self.load_history()
        
        turn = [
            {
                "role": "user",
                "content": user_message,
                "intent": intent,
            },
            {
                "role": "assistant", 
                "content": assistant_message,
            }
        ]
        
        history.extend(turn)
        
        # Keep only last N messages
        if len(history) > settings.AGENT_MAX_HISTORY_MESSAGES * 2:  # *2 because each turn has 2 messages
            history = history[-(settings.AGENT_MAX_HISTORY_MESSAGES * 2):]
        
        await self.redis.set(self.history_key, json.dumps(history))
    
    async def store_pending_intent(self, intent_result: Dict[str, Any]):
        """
        Store partial intent for clarification follow-up.
        """
        await self.redis.setex(
            self.pending_key,
            600,  # 10 minutes
            json.dumps(intent_result)
        )
    
    async def load_pending_intent(self) -> Optional[Dict[str, Any]]:
        """
        Load pending intent if exists.
        """
        data = await self.redis.get(self.pending_key)
        if data:
            return json.loads(data)
        return None

    async def increment_clarify_count(self) -> int:
        """
        Increment the clarification turn counter and return the new count.
        """
        count = await self.redis.incr(self.clarify_count_key)
        await self.redis.expire(self.clarify_count_key, 600)
        return int(count)

    async def get_clarify_count(self) -> int:
        """
        Get the number of clarification turns used for this session.
        """
        value = await self.redis.get(self.clarify_count_key)
        return int(value) if value else 0

    async def reset_clarify_count(self):
        """
        Reset the clarification counter.
        """
        await self.redis.delete(self.clarify_count_key)

    async def clear_pending_intent(self):
        """
        Clear pending intent after resolution.
        """
        await self.redis.delete(self.pending_key)