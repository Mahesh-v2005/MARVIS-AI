"""MARVIS Chat API"""
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.auth.security import verify_session
from backend.core.config import settings
from backend.database.database import get_db
from backend.database.models import Conversation, Message
from packages.ai-core.providers import ChatMessage, model_router


router = APIRouter()


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=20000)
    conversation_id: str | None = None
    model: str | None = None
    language: str = "english"
    stream: bool = False


class ChatResponse(BaseModel):
    conversation_id: str
    content: str
    model: str
    provider: str


def get_current_user(request: Request, db: Session = Depends(get_db)):
    """Get current authenticated user"""
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    session = verify_session(db, token)
    if not session:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return session.owner_id


@router.post("/", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    current_user: int = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Send a chat message"""
    
    # Get or create conversation
    if request.conversation_id:
        conversation = db.query(Conversation).filter(
            Conversation.id == request.conversation_id
        ).first()
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
    else:
        conversation = Conversation(
            id=str(uuid.uuid4()),
            title=request.message[:100],
            language=request.language
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
    
    # Get conversation history
    messages = db.query(Message).filter(
        Message.conversation_id == conversation.id
    ).order_by(Message.id).all()
    
    # Build message history
    chat_messages = [
        ChatMessage(role=msg.role, content=msg.content)
        for msg in messages
    ]
    
    # Add system message for language
    language_instructions = {
        "english": "Respond in clear English.",
        "tamil": "Respond in Tamil script. Keep technical terms in English.",
        "tanglish": "Respond in Tanglish (Tamil written in English letters mixed with English).",
        "hindi": "Respond in Hindi. Keep technical terms in English."
    }
    
    system_message = ChatMessage(
        role="system",
        content=language_instructions.get(request.language, language_instructions["english"])
    )
    chat_messages.insert(0, system_message)
    
    # Add user message
    chat_messages.append(ChatMessage(role="user", content=request.message))
    
    # Get AI provider
    provider = model_router.get_provider()
    
    # Get response
    response = await provider.chat_async(
        messages=chat_messages,
        model=request.model
    )
    
    # Save messages
    user_msg = Message(
        conversation_id=conversation.id,
        role="user",
        content=request.message
    )
    assistant_msg = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=response.content,
        model_used=response.model
    )
    
    db.add(user_msg)
    db.add(assistant_msg)
    
    # Update conversation
    conversation.updated_at = datetime.now()
    db.commit()
    
    return ChatResponse(
        conversation_id=conversation.id,
        content=response.content,
        model=response.model,
        provider=response.provider
    )


@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    current_user: int = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Stream chat response"""
    
    # Get or create conversation
    if request.conversation_id:
        conversation = db.query(Conversation).filter(
            Conversation.id == request.conversation_id
        ).first()
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
    else:
        conversation = Conversation(
            id=str(uuid.uuid4()),
            title=request.message[:100],
            language=request.language
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
    
    # Get conversation history
    messages = db.query(Message).filter(
        Message.conversation_id == conversation.id
    ).order_by(Message.id).all()
    
    # Build message history
    chat_messages = [
        ChatMessage(role=msg.role, content=msg.content)
        for msg in messages
    ]
    
    # Add system message
    language_instructions = {
        "english": "Respond in clear English.",
        "tamil": "Respond in Tamil script.",
        "tanglish": "Respond in Tanglish.",
        "hindi": "Respond in Hindi."
    }
    
    system_message = ChatMessage(
        role="system",
        content=language_instructions.get(request.language, language_instructions["english"])
    )
    chat_messages.insert(0, system_message)
    chat_messages.append(ChatMessage(role="user", content=request.message))
    
    # Get AI provider
    provider = model_router.get_provider()
    
    # Save user message
    user_msg = Message(
        conversation_id=conversation.id,
        role="user",
        content=request.message
    )
    db.add(user_msg)
    db.commit()
    
    # Stream response
    async def generate():
        full_content = []
        async for chunk in provider.stream(messages=chat_messages, model=request.model):
            full_content.append(chunk)
            yield chunk
        
        # Save assistant message after streaming
        assistant_msg = Message(
            conversation_id=conversation.id,
            role="assistant",
            content="".join(full_content)
        )
        db.add(assistant_msg)
        conversation.updated_at = datetime.now()
        db.commit()
    
    return StreamingResponse(generate(), media_type="text/plain")


@router.get("/conversations")
async def list_conversations(
    current_user: int = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List all conversations"""
    conversations = db.query(Conversation).order_by(
        Conversation.updated_at.desc()
    ).limit(50).all()
    
    return {
        "conversations": [
            {
                "id": conv.id,
                "title": conv.title,
                "language": conv.language,
                "created_at": conv.created_at.isoformat(),
                "updated_at": conv.updated_at.isoformat(),
                "pinned": conv.pinned,
                "archived": conv.archived
            }
            for conv in conversations
        ]
    }


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    current_user: int = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get conversation with messages"""
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id
    ).first()
    
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    messages = db.query(Message).filter(
        Message.conversation_id == conversation_id
    ).order_by(Message.id).all()
    
    return {
        "id": conversation.id,
        "title": conversation.title,
        "language": conversation.language,
        "messages": [
            {
                "role": msg.role,
                "content": msg.content,
                "created_at": msg.created_at.isoformat()
            }
            for msg in messages
        ]
    }


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    current_user: int = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a conversation"""
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id
    ).first()
    
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    db.delete(conversation)
    db.commit()
    
    return {"deleted": True}
