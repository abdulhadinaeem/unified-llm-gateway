"""
Response models for OpenAI-compatible API.
"""
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, Field
import time


class Usage(BaseModel):
    """Token usage information."""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class MessageResponse(BaseModel):
    """Chat message in response."""
    role: str
    content: str
    function_call: Optional[Dict[str, Any]] = None


class Choice(BaseModel):
    """Single completion choice."""
    index: int
    message: MessageResponse
    finish_reason: Optional[str] = "stop"
    logprobs: Optional[Any] = None


class Meta(BaseModel):
    """Gateway metadata."""
    provider: str
    actual_model: str
    response_time_ms: float
    fallback_used: bool = False
    providers_tried: Optional[List[str]] = None
    cached: bool = False


class ChatCompletionResponse(BaseModel):
    """OpenAI-compatible chat completion response."""
    
    id: str = Field(default_factory=lambda: f"chatcmpl-{int(time.time() * 1000)}")
    object: str = "chat.completion"
    created: int = Field(default_factory=lambda: int(time.time()))
    model: str
    choices: List[Choice]
    usage: Usage
    system_fingerprint: Optional[str] = None
    
    # Custom gateway metadata
    meta: Optional[Meta] = None


class StreamChoice(BaseModel):
    """Streaming chunk choice."""
    index: int
    delta: Dict[str, Any]
    finish_reason: Optional[str] = None


class ChatCompletionChunk(BaseModel):
    """OpenAI-compatible streaming chunk."""
    
    id: str
    object: str = "chat.completion.chunk"
    created: int
    model: str
    choices: List[StreamChoice]
    system_fingerprint: Optional[str] = None


class ModelInfo(BaseModel):
    """Model information."""
    id: str
    object: str = "model"
    created: int = Field(default_factory=lambda: int(time.time()))
    owned_by: str
    permission: List[Any] = []
    root: str
    parent: Optional[str] = None
    
    # Custom fields
    provider: str
    capabilities: List[str] = []
    context_window: Optional[int] = None
    max_tokens: Optional[int] = None


class ModelList(BaseModel):
    """List of available models."""
    object: str = "list"
    data: List[ModelInfo]


class ErrorResponse(BaseModel):
    """Error response."""
    error: Dict[str, Any]
    meta: Optional[Dict[str, Any]] = None


class HealthResponse(BaseModel):
    """Health check response."""
    status: Literal["healthy", "degraded", "unhealthy"]
    version: str
    providers: Dict[str, Dict[str, Any]]
    redis_connected: bool
    uptime_seconds: float
