from fastapi import APIRouter, Depends, HTTPException
from typing import List
from uuid import UUID
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from redis.asyncio import Redis
from app.api.deps import get_db, get_current_user
from app.core.redis import get_redis
from app.agent.orchestrator import AgentOrchestrator
from app.models.user import User
from app.models.chat import ChatSession, ChatMessage as DBMessage
from app.schemas.chat import ChatSessionResponse, ChatSessionListResponse, ChatMessageResponse, ChatSessionCreate
from sqlalchemy import select, desc

router = APIRouter()

@router.get("/sessions", response_model=ChatSessionListResponse)
async def list_sessions(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """List all chat sessions for the current user."""
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.user_id == user.id)
        .order_by(desc(ChatSession.updated_at))
        .limit(20)
    )
    sessions = result.scalars().all()
    return {"sessions": sessions}

@router.get("/sessions/{session_id}/messages", response_model=List[ChatMessageResponse])
async def get_session_messages(
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get all messages for a specific session."""
    # Verify ownership
    session_result = await db.execute(
        select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == user.id)
    )
    if not session_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Session not found")
        
    result = await db.execute(
        select(DBMessage)
        .where(DBMessage.session_id == session_id)
        .order_by(DBMessage.created_at)
    )
    return result.scalars().all()

@router.post("/sessions", response_model=ChatSessionResponse)
async def create_session(
    session_in: ChatSessionCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create a new chat session."""
    session = ChatSession(
        user_id=user.id,
        title=session_in.title
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session

class ChatRequest(BaseModel):
    message: str
    session_id: str

@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    """
    Main chat endpoint - streams agent responses.
    """
    try:
        agent = AgentOrchestrator(
            db=db,
            redis=redis,
            user=user,
            session_id=request.session_id
        )
        
        async def event_generator():
            async for token in agent.handle_message(request.message):
                yield f"data: {token}\n\n"
            yield "data: [DONE]\n\n"
            
        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chat error: {str(e)}")

