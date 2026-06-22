"""
Request and Response Models for OpenAI-compatible API.
"""
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, Field
import time


# ============================================================================
# Request Models
# ============================================================================

class Message(BaseModel):
    """Chat message model."""
    role: Literal["system", "user", "assistant", "function"]
    content: str
    name: Optional[str] = None
    function_call: Optional[Dict[str, Any]] = None


class ChatCompletionRequest(BaseModel):
    """OpenAI-compatible chat completion request."""
    
    model: str = Field(
        default="auto",
        description="Model to use: 'auto', 'groq/llama-3.3-70b', 'g4f/gpt-4o', etc."
    )
    messages: List[Message] = Field(
        ...,
        description="List of messages in the conversation",
        min_length=1
    )
    temperature: Optional[float] = Field(
        default=0.7,
        ge=0.0,
        le=2.0,
        description="Sampling temperature"
    )
    top_p: Optional[float] = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Nucleus sampling parameter"
    )
    n: Optional[int] = Field(
        default=1,
        ge=1,
        le=1,
        description="Number of completions (only 1 supported)"
    )
    stream: Optional[bool] = Field(
        default=False,
        description="Whether to stream responses"
    )
    stop: Optional[str | List[str]] = Field(
        default=None,
        description="Stop sequences"
    )
    max_tokens: Optional[int] = Field(
        default=None,
        ge=1,
        description="Maximum tokens to generate"
    )
    presence_penalty: Optional[float] = Field(
        default=0.0,
        ge=-2.0,
        le=2.0,
        description="Presence penalty"
    )
    frequency_penalty: Optional[float] = Field(
        default=0.0,
        ge=-2.0,
        le=2.0,
        description="Frequency penalty"
    )
    
    # Custom gateway parameters
    routing_preference: Optional[Literal["speed", "quality", "balanced"]] = Field(
        default="balanced",
        description="Routing preference: speed, quality, or balanced"
    )
    task_type: Optional[Literal["coding", "math", "reasoning", "chat", "general"]] = Field(
        default=None,
        description="Hint for task-aware routing"
    )
    fallback_enabled: Optional[bool] = Field(
        default=True,
        description="Enable automatic fallback to other providers"
    )


# ============================================================================
# Response Models
# ============================================================================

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


# ============================================================================
# Model Management
# ============================================================================

class ModelInfo(BaseModel):
    """Model information."""
    id: str
    object: str = "model"
    created: int = Field(default_factory=lambda: int(time.time()))
    owned_by: str
    
    # Custom fields
    provider: str
    capabilities: List[str] = []
    context_window: Optional[int] = None
    max_tokens: Optional[int] = None


class ModelList(BaseModel):
    """List of available models."""
    object: str = "list"
    data: List[ModelInfo]


# ============================================================================
# Error & Health
# ============================================================================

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
