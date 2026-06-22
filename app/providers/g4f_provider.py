"""
g4f Provider Wrapper
Handles integration with g4f.client for free model access with proper async support.
"""
import asyncio
import time
import json
from typing import Optional, AsyncGenerator

import structlog
from g4f.client import Client as G4FClient
from g4f.Provider import RetryProvider

from app.models import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    Choice,
    MessageResponse,
    Usage
)

logger = structlog.get_logger()


class G4FProvider:
    """
    Wrapper for g4f client with error handling and async support.
    g4f provides access to multiple free AI models.
    """
    
    def __init__(self):
        self.client: Optional[G4FClient] = None
        self.is_initialized = False
    
    async def initialize(self):
        """Initialize g4f client."""
        try:
            # Run client initialization in thread pool since it's synchronous
            loop = asyncio.get_event_loop()
            self.client = await loop.run_in_executor(None, G4FClient)
            self.is_initialized = True
            logger.info("g4f client initialized successfully")
        except Exception as e:
            logger.error("Failed to initialize g4f client", error=str(e))
            raise
    
    def _convert_messages(self, messages: list) -> list:
        """Convert Pydantic Message objects to dict format for g4f."""
        return [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]
    
    async def chat_completion(
        self,
        request: ChatCompletionRequest,
        model: str
    ) -> ChatCompletionResponse:
        """
        Execute non-streaming chat completion via g4f.
        
        Args:
            request: Chat completion request
            model: Model name (without g4f/ prefix)
        
        Returns:
            ChatCompletionResponse with standardized format
        """
        if not self.client or not self.is_initialized:
            raise Exception("g4f client not initialized")
        
        try:
            messages = self._convert_messages(request.messages)
            
            # Run g4f completion in thread pool (it's synchronous)
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.client.chat.completions.create(
                    model=model or "gpt-4o",
                    messages=messages,
                    temperature=request.temperature,
                    max_tokens=request.max_tokens,
                    top_p=request.top_p,
                    stream=False
                )
            )
            
            # Extract content from response
            content = ""
            if hasattr(response, 'choices') and len(response.choices) > 0:
                choice = response.choices[0]
                if hasattr(choice, 'message') and hasattr(choice.message, 'content'):
                    content = choice.message.content or ""
            
            # Build standardized response
            response_id = f"chatcmpl-g4f-{int(time.time() * 1000)}"
            
            return ChatCompletionResponse(
                id=response_id,
                model=f"g4f/{model}",
                choices=[
                    Choice(
                        index=0,
                        message=MessageResponse(
                            role="assistant",
                            content=content
                        ),
                        finish_reason="stop"
                    )
                ],
                usage=Usage(
                    prompt_tokens=0,  # g4f doesn't provide token counts
                    completion_tokens=0,
                    total_tokens=0
                )
            )
        
        except Exception as e:
            error_msg = str(e).lower()
            
            # Enhance error messages
            if "rate" in error_msg or "429" in error_msg:
                raise Exception(f"g4f rate limit: {str(e)}")
            elif "timeout" in error_msg:
                raise Exception(f"g4f timeout: {str(e)}")
            elif "provider" in error_msg or "model" in error_msg:
                raise Exception(f"g4f model/provider error: {str(e)}")
            else:
                raise Exception(f"g4f error: {str(e)}")
    
    async def chat_completion_stream(
        self,
        request: ChatCompletionRequest,
        model: str
    ) -> AsyncGenerator[str, None]:
        """
        Execute streaming chat completion via g4f.
        
        Args:
            request: Chat completion request
            model: Model name (without g4f/ prefix)
        
        Yields:
            Server-sent event formatted chunks
        """
        if not self.client or not self.is_initialized:
            raise Exception("g4f client not initialized")
        
        try:
            messages = self._convert_messages(request.messages)
            chunk_id = f"chatcmpl-g4f-{int(time.time() * 1000)}"
            
            # Create streaming response in thread pool
            loop = asyncio.get_event_loop()
            stream = await loop.run_in_executor(
                None,
                lambda: self.client.chat.completions.create(
                    model=model or "gpt-4o",
                    messages=messages,
                    temperature=request.temperature,
                    max_tokens=request.max_tokens,
                    top_p=request.top_p,
                    stream=True
                )
            )
            
            # Stream chunks
            # Note: g4f stream is synchronous, so we process in executor
            def process_stream():
                chunks = []
                try:
                    for chunk in stream:
                        if hasattr(chunk, 'choices') and len(chunk.choices) > 0:
                            choice = chunk.choices[0]
                            if hasattr(choice, 'delta') and hasattr(choice.delta, 'content'):
                                content = choice.delta.content
                                if content:
                                    chunks.append(content)
                except Exception as e:
                    logger.error("g4f_stream_processing_error", error=str(e))
                return chunks
            
            # Process stream in thread pool
            content_chunks = await loop.run_in_executor(None, process_stream)
            
            # Yield chunks in SSE format
            for content in content_chunks:
                chunk_data = {
                    "id": chunk_id,
                    "object": "chat.completion.chunk",
                    "created": int(time.time()),
                    "model": f"g4f/{model}",
                    "choices": [{
                        "index": 0,
                        "delta": {"content": content},
                        "finish_reason": None
                    }]
                }
                yield f"data: {json.dumps(chunk_data)}\n\n"
                
                # Small delay to avoid overwhelming the client
                await asyncio.sleep(0.01)
            
            # Send final chunk
            finish_chunk = {
                "id": chunk_id,
                "object": "chat.completion.chunk",
                "created": int(time.time()),
                "model": f"g4f/{model}",
                "choices": [{
                    "index": 0,
                    "delta": {},
                    "finish_reason": "stop"
                }]
            }
            yield f"data: {json.dumps(finish_chunk)}\n\n"
            yield "data: [DONE]\n\n"
        
        except Exception as e:
            logger.error("g4f_stream_error", error=str(e))
            raise Exception(f"g4f streaming error: {str(e)}")
    
    async def health_check(self) -> bool:
        """Check if g4f provider is healthy."""
        return self.is_initialized and self.client is not None
