from __future__ import annotations

import time
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class Document(BaseModel):
    content: str
    source: str
    doc_type: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Chunk(BaseModel):
    content: str
    source: str
    doc_type: str
    chunk_index: int
    start_char: int = 0
    end_char: int = 0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RetrievedChunk(BaseModel):
    chunk: Chunk
    score: float
    rerank_score: Optional[float] = None


class SourceReference(BaseModel):
    source: str
    doc_type: str
    page_number: Optional[int] = None
    section_header: Optional[str] = None
    chunk_index: int
    score: float


class RAGResponse(BaseModel):
    answer: str
    sources: List[SourceReference]
    query: str
    retrieved_count: int


class IngestResult(BaseModel):
    files: int
    chunks: int
    errors: List[str] = Field(default_factory=list)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    sources: List[SourceReference] = Field(default_factory=list)
    timestamp: float = Field(default_factory=time.time)


class ConversationMeta(BaseModel):
    id: str
    title: str
    created_at: float
    updated_at: float
    turn_count: int = 0


class ConversationDetail(BaseModel):
    id: str
    title: str
    created_at: float
    updated_at: float
    turn_count: int
    messages: List[ChatMessage]
    summary: Optional[str] = None


class ChatRequest(BaseModel):
    question: str
    conversation_id: Optional[str] = None


class UserRegister(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_]+$")
    email: Optional[str] = None
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserProfile(BaseModel):
    id: str
    username: str
    email: Optional[str] = None
    created_at: float


class RefreshRequest(BaseModel):
    refresh_token: str
