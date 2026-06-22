"""
Provider implementations for all LLM backends.
Handles g4f, LiteLLM, and custom provider integrations.
"""
import asyncio
from typing import Optional, Dict, Any, AsyncGenerator, List
from abc import ABC, abstractmethod
import time

from app.core.config import settings
from app.utils.logging import get_logger
from app.utils.exceptions import ProviderError, RateLimitError, TimeoutError as GatewayTimeoutError
from app.models.request import ChatCompletionRequest

logger = get_logger(__name__)


class BaseProvider(ABC):
    """Base class for all LLM providers."""
    
    def __init__(self, name: str):
        self.name = name
        self.is_healthy = True
        self.last_error_time = 0
        self.consecutive_errors = 0
    
    @abstractmethod
    async def chat_completion(
        self,
        request: ChatCompletionRequest,
    ) -> Dict[str, Any]:
        """Generate a chat completion."""
        pass
    
    @abstractmethod
    async def chat_completion_stream(
        self,
        request: ChatCompletionRequest,
    ) -> AsyncGenerator[str, None]:
        """Generate a streaming chat completion."""
        pass
    
    def mark_error(self):
        """Mark provider as having an error."""
        self.consecutive_errors += 1
        self.last_error_time = time.time()
        
        # Mark unhealthy after 3 consecutive errors
        if self.consecutive_errors >= 3:
            self.is_healthy = False
            logger.warning(f"Provider {self.name} marked unhealthy after {self.consecutive_errors} errors")
    
    def mark_success(self):
        """Mark provider as successful."""
        self.consecutive_errors = 0
        if not self.is_healthy:
            self.is_healthy = True
            logger.info(f"Provider {self.name} recovered and marked healthy")
    
    async def health_check(self) -> bool:
        """Check if provider is healthy."""
        # Auto-recover after 5 minutes
        if not self.is_healthy and (time.time() - self.last_error_time) > 300:
            logger.info(f"Auto-recovering provider {self.name}")
            self.is_healthy = True
            self.consecutive_errors = 0
        
        return self.is_healthy


class G4FProvider(BaseProvider):
    """g4f provider for accessing dozens of free models."""
    
    def __init__(self):
        super().__init__("g4f")
        self.client = None
        self._initialize_client()
    
    def _initialize_client(self):
        """Initialize g4f client."""
        try:
            from g4f.client import Client
            self.client = Client()
            logger.info("G4F client initialized")
        except Exception as e:
            logger.error("Failed to initialize g4f client", error=str(e))
            self.is_healthy = False
    
    def _extract_model_name(self, model_str: str) -> str:
        """Extract model name from 'g4f/model-name' format."""
        if model_str.startswith("g4f/"):
            return model_str[4:]
        return model_str
    
    def _convert_messages(self, messages: List) -> List[Dict]:
        """Convert Pydantic messages to dict format."""
        return [{"role": msg.role, "content": msg.content} for msg in messages]
    
    async def chat_completion(
        self,
        request: ChatCompletionRequest,
    ) -> Dict[str, Any]:
        """Generate chat completion using g4f."""
        if not self.client:
            raise ProviderError("G4F client not initialized", provider="g4f")
        
        try:
            model_name = self._extract_model_name(request.model)
            messages = self._convert_messages(request.messages)
            
            # Run g4f in thread pool since it's synchronous
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    temperature=request.temperature,
                    max_tokens=request.max_tokens,
                    web_search=request.web_search,
                    stream=False,
                )
            )
            
            # Convert to OpenAI format
            result = {
                "id": f"chatcmpl-g4f-{int(time.time() * 1000)}",
                "object": "chat.completion",
                "created": int(time.time()),
                "model": model_name,
                "choices": [{
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": response.choices[0].message.content
                    },
                    "finish_reason": "stop"
                }],
                "usage": {
                    "prompt_tokens": 0,  # g4f doesn't always provide this
                    "completion_tokens": 0,
                    "total_tokens": 0,
                }
            }
            
            self.mark_success()
            return result
            
        except Exception as e:
            self.mark_error()
            error_msg = str(e).lower()
            
            if "rate" in error_msg or "limit" in error_msg or "429" in error_msg:
                raise RateLimitError(f"G4F rate limit: {str(e)}", provider="g4f")
            elif "timeout" in error_msg:
                raise GatewayTimeoutError(f"G4F timeout: {str(e)}", provider="g4f")
            else:
                raise ProviderError(f"G4F error: {str(e)}", provider="g4f")
    
    async def chat_completion_stream(
        self,
        request: ChatCompletionRequest,
    ) -> AsyncGenerator[str, None]:
        """Stream chat completion using g4f."""
        if not self.client:
            raise ProviderError("G4F client not initialized", provider="g4f")
        
        try:
            model_name = self._extract_model_name(request.model)
            messages = self._convert_messages(request.messages)
            
            # Run streaming in thread pool
            loop = asyncio.get_event_loop()
            stream = await loop.run_in_executor(
                None,
                lambda: self.client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    temperature=request.temperature,
                    max_tokens=request.max_tokens,
                    web_search=request.web_search,
                    stream=True,
                )
            )
            
            chunk_id = f"chatcmpl-g4f-{int(time.time() * 1000)}"
            
            for chunk in stream:
                if chunk.choices[0].delta.content:
                    chunk_data = {
                        "id": chunk_id,
                        "object": "chat.completion.chunk",
                        "created": int(time.time()),
                        "model": model_name,
                        "choices": [{
                            "index": 0,
                            "delta": {"content": chunk.choices[0].delta.content},
                            "finish_reason": None
                        }]
                    }
                    yield f"data: {self._json_dumps(chunk_data)}\n\n"
            
            # Send finish chunk
            finish_chunk = {
                "id": chunk_id,
                "object": "chat.completion.chunk",
                "created": int(time.time()),
                "model": model_name,
                "choices": [{
                    "index": 0,
                    "delta": {},
                    "finish_reason": "stop"
                }]
            }
            yield f"data: {self._json_dumps(finish_chunk)}\n\n"
            yield "data: [DONE]\n\n"
            
            self.mark_success()
            
        except Exception as e:
            self.mark_error()
            raise ProviderError(f"G4F streaming error: {str(e)}", provider="g4f")
    
    def _json_dumps(self, obj: Dict) -> str:
        """JSON dumps helper."""
        import json
        return json.dumps(obj, separators=(',', ':'))


class LiteLLMProvider(BaseProvider):
    """Provider wrapper for LiteLLM (handles official APIs)."""
    
    def __init__(self, provider_name: str, api_key: Optional[str] = None):
        super().__init__(provider_name)
        self.api_key = api_key or settings.get_provider_key(provider_name)
        
        if not self.api_key and provider_name not in ["g4f"]:
            logger.warning(f"No API key configured for {provider_name}")
            self.is_healthy = False
    
    def _get_litellm_model_name(self, request: ChatCompletionRequest) -> str:
        """Convert request model to LiteLLM format."""
        model = request.model
        
        # If already prefixed with provider, use as-is
        if "/" in model:
            return model
        
        # Map common model names to provider-specific format
        model_map = {
            "groq": {
                "llama-3.3-70b": "groq/llama-3.3-70b-versatile",
                "mixtral-8x7b": "groq/mixtral-8x7b-32768",
                "llama-3.1-70b": "groq/llama-3.1-70b-versatile",
            },
            "cerebras": {
                "llama-3.3-70b": "cerebras/llama-3.3-70b",
                "qwen-coder": "cerebras/qwen3-coder-480b",
            },
            "gemini": {
                "flash": "gemini/gemini-2.5-flash",
                "pro": "gemini/gemini-2.5-pro",
            },
            "openrouter": {
                "deepseek-v3": "openrouter/deepseek/deepseek-chat",
            }
        }
        
        if self.name in model_map and model in model_map[self.name]:
            return model_map[self.name][model]
        
        # Default: prefix with provider name
        return f"{self.name}/{model}"
    
    async def chat_completion(
        self,
        request: ChatCompletionRequest,
    ) -> Dict[str, Any]:
        """Generate chat completion using LiteLLM."""
        try:
            import litellm
            
            # Configure API key
            if self.api_key:
                litellm.api_key = self.api_key
            
            model = self._get_litellm_model_name(request)
            messages = [{"role": msg.role, "content": msg.content} for msg in request.messages]
            
            response = await litellm.acompletion(
                model=model,
                messages=messages,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                top_p=request.top_p,
                timeout=settings.request_timeout,
            )
            
            # Convert to dict
            result = {
                "id": response.id,
                "object": "chat.completion",
                "created": response.created,
                "model": response.model,
                "choices": [
                    {
                        "index": choice.index,
                        "message": {
                            "role": choice.message.role,
                            "content": choice.message.content,
                        },
                        "finish_reason": choice.finish_reason,
                    }
                    for choice in response.choices
                ],
                "usage": {
                    "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                    "completion_tokens": response.usage.completion_tokens if response.usage else 0,
                    "total_tokens": response.usage.total_tokens if response.usage else 0,
                }
            }
            
            self.mark_success()
            return result
            
        except Exception as e:
            self.mark_error()
            error_msg = str(e).lower()
            
            if "rate" in error_msg or "429" in error_msg:
                raise RateLimitError(f"{self.name} rate limit: {str(e)}", provider=self.name)
            elif "timeout" in error_msg:
                raise GatewayTimeoutError(f"{self.name} timeout: {str(e)}", provider=self.name)
            elif "auth" in error_msg or "401" in error_msg or "403" in error_msg:
                raise ProviderError(f"{self.name} auth error: {str(e)}", provider=self.name)
            else:
                raise ProviderError(f"{self.name} error: {str(e)}", provider=self.name)
    
    async def chat_completion_stream(
        self,
        request: ChatCompletionRequest,
    ) -> AsyncGenerator[str, None]:
        """Stream chat completion using LiteLLM."""
        try:
            import litellm
            import json
            
            if self.api_key:
                litellm.api_key = self.api_key
            
            model = self._get_litellm_model_name(request)
            messages = [{"role": msg.role, "content": msg.content} for msg in request.messages]
            
            response = await litellm.acompletion(
                model=model,
                messages=messages,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                top_p=request.top_p,
                timeout=settings.request_timeout,
                stream=True,
            )
            
            async for chunk in response:
                if hasattr(chunk, 'choices') and len(chunk.choices) > 0:
                    choice = chunk.choices[0]
                    
                    chunk_data = {
                        "id": chunk.id,
                        "object": "chat.completion.chunk",
                        "created": chunk.created,
                        "model": chunk.model,
                        "choices": [{
                            "index": 0,
                            "delta": {},
                            "finish_reason": choice.finish_reason
                        }]
                    }
                    
                    if hasattr(choice, 'delta') and hasattr(choice.delta, 'content'):
                        if choice.delta.content:
                            chunk_data["choices"][0]["delta"]["content"] = choice.delta.content
                    
                    yield f"data: {json.dumps(chunk_data)}\n\n"
            
            yield "data: [DONE]\n\n"
            self.mark_success()
            
        except Exception as e:
            self.mark_error()
            raise ProviderError(f"{self.name} streaming error: {str(e)}", provider=self.name)


class ProviderManager:
    """Manages all LLM providers and routing."""
    
    def __init__(self):
        self.providers: Dict[str, BaseProvider] = {}
        self._initialize_providers()
    
    def _initialize_providers(self):
        """Initialize all enabled providers."""
        logger.info("Initializing providers...")
        
        # Initialize g4f
        if settings.enable_g4f:
            self.providers["g4f"] = G4FProvider()
        
        # Initialize LiteLLM-based providers
        if settings.enable_groq and settings.groq_api_key:
            self.providers["groq"] = LiteLLMProvider("groq")
        
        if settings.enable_cerebras and settings.cerebras_api_key:
            self.providers["cerebras"] = LiteLLMProvider("cerebras")
        
        if settings.enable_gemini and settings.gemini_api_key:
            self.providers["gemini"] = LiteLLMProvider("gemini")
        
        if settings.enable_openrouter and settings.openrouter_api_key:
            self.providers["openrouter"] = LiteLLMProvider("openrouter")
        
        if settings.enable_together and settings.together_api_key:
            self.providers["together"] = LiteLLMProvider("together")
        
        if settings.enable_deepseek and settings.deepseek_api_key:
            self.providers["deepseek"] = LiteLLMProvider("deepseek")
        
        logger.info(f"Initialized {len(self.providers)} providers", providers=list(self.providers.keys()))
    
    def get_provider(self, name: str) -> Optional[BaseProvider]:
        """Get a provider by name."""
        return self.providers.get(name)
    
    async def get_healthy_providers(self) -> List[str]:
        """Get list of healthy provider names."""
        healthy = []
        for name, provider in self.providers.items():
            if await provider.health_check():
                healthy.append(name)
        return healthy
    
    async def health_status(self) -> Dict[str, Dict[str, Any]]:
        """Get health status of all providers."""
        status = {}
        for name, provider in self.providers.items():
            is_healthy = await provider.health_check()
            status[name] = {
                "healthy": is_healthy,
                "consecutive_errors": provider.consecutive_errors,
                "last_error_time": provider.last_error_time,
            }
        return status


# Global provider manager instance
provider_manager = ProviderManager()
