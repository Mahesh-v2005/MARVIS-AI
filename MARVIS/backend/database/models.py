"""MARVIS Database Models"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean, Column, DateTime, ForeignKey, Integer, 
    String, Text, Float, JSON, Enum as SQLEnum
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import enum


Base = declarative_base()


def utcnow() -> datetime:
    """Get current UTC timestamp"""
    return datetime.now(timezone.utc)


class Owner(Base):
    """Owner account - single owner per MARVIS instance"""
    __tablename__ = "owners"
    
    id = Column(Integer, primary_key=True, default=1)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)
    
    devices = relationship("Device", back_populates="owner", cascade="all, delete-orphan")
    sessions = relationship("Session", back_populates="owner", cascade="all, delete-orphan")


class Device(Base):
    """Authorized devices"""
    __tablename__ = "devices"
    
    id = Column(String(36), primary_key=True)
    owner_id = Column(Integer, ForeignKey("owners.id"), nullable=False)
    name = Column(String(255), nullable=False)
    device_type = Column(String(50), nullable=False)  # laptop, phone, tablet
    fingerprint = Column(String(255), nullable=False, unique=True)
    public_key = Column(Text, nullable=True)
    approved = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    last_seen = Column(DateTime, nullable=True)
    revoked_at = Column(DateTime, nullable=True)
    
    owner = relationship("Owner", back_populates="devices")
    sessions = relationship("Session", back_populates="device", cascade="all, delete-orphan")


class Session(Base):
    """User sessions across devices"""
    __tablename__ = "sessions"
    
    id = Column(String(36), primary_key=True)
    owner_id = Column(Integer, ForeignKey("owners.id"), nullable=False)
    device_id = Column(String(36), ForeignKey("devices.id"), nullable=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    expires_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime, nullable=True)
    
    owner = relationship("Owner", back_populates="sessions")
    device = relationship("Device", back_populates="sessions")


class LoginAttempt(Base):
    """Track login attempts for rate limiting"""
    __tablename__ = "login_attempts"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    device_fingerprint = Column(String(255), nullable=True)
    ip_address = Column(String(45), nullable=True)
    attempted_at = Column(Float, nullable=False)
    successful = Column(Boolean, nullable=False, default=False)


class Conversation(Base):
    """Chat conversations"""
    __tablename__ = "conversations"
    
    id = Column(String(36), primary_key=True)
    title = Column(String(500), nullable=False)
    language = Column(String(20), nullable=False, default="english")
    archived = Column(Boolean, nullable=False, default=False)
    pinned = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)
    
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")


class Message(Base):
    """Chat messages"""
    __tablename__ = "messages"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(String(36), ForeignKey("conversations.id"), nullable=False)
    role = Column(String(20), nullable=False)  # user, assistant, system
    content = Column(Text, nullable=False)
    model_used = Column(String(100), nullable=True)
    context_used = Column(JSON, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    edited_at = Column(DateTime, nullable=True)
    
    conversation = relationship("Conversation", back_populates="messages")


class CodeChunk(Base):
    """Indexed code chunks for semantic search"""
    __tablename__ = "code_chunks"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(String(36), nullable=False, default="default")
    file_path = Column(String(1000), nullable=False)
    start_line = Column(Integer, nullable=False)
    end_line = Column(Integer, nullable=False)
    chunk_type = Column(String(50), nullable=False)  # function, class, method, document
    symbol_name = Column(String(255), nullable=True)
    content = Column(Text, nullable=False)
    language = Column(String(50), nullable=True)
    indexed_at = Column(DateTime, nullable=False, default=utcnow)


class KnowledgeDocument(Base):
    """RAG knowledge documents"""
    __tablename__ = "knowledge_documents"
    
    id = Column(String(36), primary_key=True)
    collection = Column(String(255), nullable=False)
    filename = Column(String(500), nullable=False)
    file_type = Column(String(50), nullable=False)
    file_size = Column(Integer, nullable=False)
    file_hash = Column(String(64), nullable=False)
    meta_data = Column(JSON, nullable=True)
    uploaded_at = Column(DateTime, nullable=False, default=utcnow)
    
    chunks = relationship("KnowledgeChunk", back_populates="document", cascade="all, delete-orphan")


class KnowledgeChunk(Base):
    """RAG document chunks"""
    __tablename__ = "knowledge_chunks"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(String(36), ForeignKey("knowledge_documents.id"), nullable=False)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    meta_data = Column(JSON, nullable=True)
    vector_id = Column(String(100), nullable=True)  # Reference to vector DB
    
    document = relationship("KnowledgeDocument", back_populates="chunks")


class Memory(Base):
    """Long-term memory entries"""
    __tablename__ = "memories"
    
    id = Column(String(36), primary_key=True)
    memory_type = Column(String(50), nullable=False)  # preference, fact, project, learning
    key = Column(String(255), nullable=False)
    value = Column(Text, nullable=False)
    context = Column(JSON, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    accessed_at = Column(DateTime, nullable=False, default=utcnow)
    access_count = Column(Integer, nullable=False, default=0)


class ProjectInfo(Base):
    """Tracked projects"""
    __tablename__ = "projects"
    
    id = Column(String(36), primary_key=True)
    name = Column(String(255), nullable=False)
    path = Column(String(1000), nullable=False)
    language = Column(String(50), nullable=True)
    framework = Column(String(100), nullable=True)
    plan = Column(JSON, nullable=True)
    status = Column(String(50), nullable=False, default="active")
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class Permission(Base):
    """Permission settings"""
    __tablename__ = "permissions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    operation = Column(String(100), nullable=False, unique=True)
    status = Column(String(50), nullable=False, default="approval_required")
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class AuditLog(Base):
    """Security audit log"""
    __tablename__ = "audit_logs"
    
    id = Column(String(36), primary_key=True)
    timestamp = Column(DateTime, nullable=False, default=utcnow, index=True)
    event_type = Column(String(100), nullable=False, index=True)
    actor = Column(String(100), nullable=True)
    device_id = Column(String(36), nullable=True)
    resource = Column(String(255), nullable=True)
    action = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False)
    details = Column(JSON, nullable=True)
    ip_address = Column(String(45), nullable=True)


class SecurityFinding(Base):
    """Security scan findings"""
    __tablename__ = "security_findings"
    
    id = Column(String(36), primary_key=True)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=True)
    finding_type = Column(String(100), nullable=False)
    severity = Column(String(20), nullable=False)  # critical, high, medium, low, info
    file_path = Column(String(1000), nullable=True)
    line_number = Column(Integer, nullable=True)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=False)
    recommendation = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="open")
    detected_at = Column(DateTime, nullable=False, default=utcnow)
    resolved_at = Column(DateTime, nullable=True)
