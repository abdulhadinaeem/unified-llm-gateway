"""
Request models for OpenAI-compatible API.
"""
from typing import Optional, List, Dict, Any, Union, Literal
from pydantic import BaseModel, Field, field_validator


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
    stop: Optional[Union[str, List[str]]] = Field(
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
    logit_bias: Optional[Dict[str, float]] = None
    user: Optional[str] = None
    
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
    web_search: Optional[bool] = Field(
        default=False,
        description="Enable web search for g4f providers (when applicable)"
    )
    
    @field_validator("n")
    @classmethod
    def validate_n(cls, v):
        """Only support n=1 for simplicity."""
        if v != 1:
            raise ValueError("Only n=1 is supported")
        return v
    
    @field_validator("model")
    @classmethod
    def validate_model(cls, v):
        """Normalize model name."""
        return v.strip().lower() if v else "auto"
    
    def to_cache_key_dict(self) -> dict:
        """Generate dict for cache key (exclude non-deterministic fields)."""
        return {
            "model": self.model,
            "messages": [msg.model_dump() for msg in self.messages],
            "temperature": self.temperature,
            "top_p": self.top_p,
            "max_tokens": self.max_tokens,
            "task_type": self.task_type,
        }


class CompletionRequest(BaseModel):
    """OpenAI-compatible completion request (legacy)."""
    
    model: str = Field(default="auto")
    prompt: Union[str, List[str]] = Field(..., description="Prompt(s)")
    temperature: Optional[float] = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: Optional[int] = Field(default=100, ge=1)
    top_p: Optional[float] = Field(default=1.0, ge=0.0, le=1.0)
    n: Optional[int] = Field(default=1, ge=1, le=1)
    stream: Optional[bool] = Field(default=False)
    stop: Optional[Union[str, List[str]]] = None
    
    # Custom parameters
    routing_preference: Optional[Literal["speed", "quality", "balanced"]] = "balanced"
    task_type: Optional[str] = None
    fallback_enabled: Optional[bool] = True
