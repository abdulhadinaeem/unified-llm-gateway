"""
Intelligent LLM Router with fallback support.
Coordinates between LiteLLM (official providers) and g4f (free models).
"""
import asyncio
import time
import json
from typing import Optional, Dict, Any, List, AsyncGenerator
from collections import defaultdict

import structlog
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type
)

from app.core.config import settings
from app.providers.g4f_provider import G4FProvider
from app.models import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    Choice,
    MessageResponse,
    Usage,
    Meta
)

logger = structlog.get_logger()


class ProviderMetrics:
    """Track provider performance metrics."""
    
    def __init__(self):
        self.request_count = 0
        self.error_count = 0
        self.total_latency = 0.0
        self.last_success = 0.0
        self.last_error = 0.0
        self.consecutive_errors = 0
    
    def record_success(self, latency: float):
        """Record successful request."""
        self.request_count += 1
        self.total_latency += latency
        self.last_success = time.time()
        self.consecutive_errors = 0
    
    def record_error(self):
        """Record failed request."""
        self.error_count += 1
        self.last_error = time.time()
        self.consecutive_errors += 1
    
    @property
    def avg_latency(self) -> float:
        """Calculate average latency."""
        if self.request_count == 0:
            return 0.0
        return self.total_latency / self.request_count
    
    @property
    def is_healthy(self) -> bool:
        """Check if provider is healthy."""
        # Unhealthy if 5+ consecutive errors or error rate > 50%
        if self.consecutive_errors >= 5:
            return False
        if self.request_count > 10 and self.error_count / self.request_count > 0.5:
            return False
        return True


class LLMRouter:
    """
    Intelligent router for LLM requests.
    Handles provider selection, fallback, and retries.
    """
    
    def __init__(self):
        self.g4f_provider: Optional[G4FProvider] = None
        self.litellm_available = False
        self.redis_available = False
        self.metrics: Dict[str, ProviderMetrics] = defaultdict(ProviderMetrics)
        
        # Provider priority for fallback (ordered by reliability/speed)
        self.provider_priority = [
            "groq",
            "cerebras", 
            "openrouter",
            "together",
            "gemini",
            "deepseek",
            "openai",
            "fireworks",
            "g4f"
        ]
    
    async def initialize(self):
        """Initialize all providers."""
        logger.info("Initializing LLM Router")
        
        # Initialize g4f
        if settings.enable_g4f:
            try:
                self.g4f_provider = G4FProvider()
                await self.g4f_provider.initialize()
                logger.info("g4f provider initialized")
            except Exception as e:
                logger.error("Failed to initialize g4f", error=str(e))
        
        # Check LiteLLM availability
        try:
            import litellm
            self.litellm_available = True
            
            # Set API keys
            if settings.groq_api_key:
                litellm.groq_key = settings.groq_api_key
            if settings.cerebras_api_key:
                litellm.cerebras_api_key = settings.cerebras_api_key
            if settings.gemini_api_key:
                litellm.gemini_api_key = settings.gemini_api_key
            if settings.openrouter_api_key:
                litellm.openrouter_api_key = settings.openrouter_api_key
            if settings.together_api_key:
                litellm.together_api_key = settings.together_api_key
            if settings.deepseek_api_key:
                litellm.deepseek_api_key = settings.deepseek_api_key
            if settings.openai_api_key:
                litellm.openai_api_key = settings.openai_api_key
            if settings.anthropic_api_key:
                litellm.anthropic_api_key = settings.anthropic_api_key
            
            logger.info("LiteLLM initialized")
        except ImportError:
            logger.warning("LiteLLM not available")
        
        # Check Redis
        if settings.redis_enabled:
            try:
                import redis.asyncio as aioredis
                self.redis = aioredis.from_url(settings.redis_url)
                await self.redis.ping()
                self.redis_available = True
                logger.info("Redis connected")
            except Exception as e:
                logger.warning("Redis not available", error=str(e))
    
    async def cleanup(self):
        """Cleanup resources."""
        if hasattr(self, 'redis') and self.redis_available:
            await self.redis.close()
    
    def get_available_providers(self) -> List[str]:
        """Get list of available providers."""
        providers = []
        
        if settings.enable_g4f and self.g4f_provider:
            providers.append("g4f")
        
        if self.litellm_available:
            if settings.enable_groq and settings.groq_api_key:
                providers.append("groq")
            if settings.enable_cerebras and settings.cerebras_api_key:
                providers.append("cerebras")
            if settings.enable_gemini and settings.gemini_api_key:
                providers.append("gemini")
            if settings.enable_openrouter and settings.openrouter_api_key:
                providers.append("openrouter")
            if settings.enable_together and settings.together_api_key:
                providers.append("together")
            if settings.enable_deepseek and settings.deepseek_api_key:
                providers.append("deepseek")
            if settings.enable_openai and settings.openai_api_key:
                providers.append("openai")
            if settings.enable_anthropic and settings.anthropic_api_key:
                providers.append("anthropic")
        
        return providers
    
    async def get_provider_health(self) -> Dict[str, Dict[str, Any]]:
        """Get health status of all providers."""
        health = {}
        
        for provider in self.get_available_providers():
            metrics = self.metrics[provider]
            health[provider] = {
                "healthy": metrics.is_healthy,
                "requests": metrics.request_count,
                "errors": metrics.error_count,
                "avg_latency_ms": round(metrics.avg_latency * 1000, 2),
                "consecutive_errors": metrics.consecutive_errors
            }
        
        return health
    
    def _parse_model_string(self, model: str) -> tuple[str, str]:
        """
        Parse model string into provider and model name.
        
        Examples:
        - "auto" -> ("auto", "")
        - "groq/llama-3.3-70b" -> ("groq", "llama-3.3-70b")
        - "g4f/gpt-4o" -> ("g4f", "gpt-4o")
        - "gpt-4" -> ("auto", "gpt-4")
        """
        if "/" in model:
            parts = model.split("/", 1)
            return parts[0].lower(), parts[1]
        return "auto", model
    
    def _select_provider(self, request: ChatCompletionRequest) -> tuple[str, str]:
        """
        Select the best provider for a request.
        Returns (provider_name, full_model_string).
        """
        provider, model_name = self._parse_model_string(request.model)
        
        # If specific provider requested, use it
        if provider != "auto":
            if provider == "g4f":
                return "g4f", model_name or "gpt-4o"
            # For LiteLLM providers, return the full model string
            return provider, f"{provider}/{model_name}" if model_name else provider
        
        # Auto-select based on task type and provider health
        available = self.get_available_providers()
        healthy_providers = [
            p for p in available 
            if self.metrics[p].is_healthy
        ]
        
        if not healthy_providers:
            # All providers unhealthy, try any available
            healthy_providers = available
        
        if not healthy_providers:
            raise Exception("No providers available")
        
        # Select based on routing preference
        if request.routing_preference == "speed":
            # Prefer fast providers: Groq, Cerebras, g4f
            for p in ["groq", "cerebras", "g4f"]:
                if p in healthy_providers:
                    return self._get_default_model_for_provider(p)
        
        elif request.routing_preference == "quality":
            # Prefer quality providers: OpenAI, Anthropic, OpenRouter
            for p in ["openai", "anthropic", "openrouter", "gemini"]:
                if p in healthy_providers:
                    return self._get_default_model_for_provider(p)
        
        # Default: use first healthy provider by priority
        for p in self.provider_priority:
            if p in healthy_providers:
                return self._get_default_model_for_provider(p)
        
        # Fallback to first available
        return self._get_default_model_for_provider(healthy_providers[0])
    
    def _get_default_model_for_provider(self, provider: str) -> tuple[str, str]:
        """Get default model for a provider."""
        defaults = {
            "groq": ("groq", "groq/llama-3.3-70b-versatile"),
            "cerebras": ("cerebras", "cerebras/llama-3.3-70b"),
            "gemini": ("gemini", "gemini/gemini-2.0-flash-exp"),
            "openrouter": ("openrouter", "openrouter/deepseek/deepseek-chat"),
            "together": ("together", "together/meta-llama/Llama-3.3-70B-Instruct-Turbo"),
            "deepseek": ("deepseek", "deepseek/deepseek-chat"),
            "openai": ("openai", "gpt-4o-mini"),
            "anthropic": ("anthropic", "claude-3-5-sonnet-20241022"),
            "fireworks": ("fireworks", "fireworks/llama-v3p3-70b-instruct"),
            "g4f": ("g4f", "gpt-4o"),
        }
        return defaults.get(provider, (provider, provider))
    
    async def chat_completion(
        self,
        request: ChatCompletionRequest
    ) -> ChatCompletionResponse:
        """
        Execute chat completion with intelligent routing and fallback.
        """
        providers_tried = []
        last_error = None
        
        # Try primary provider
        provider, model = self._select_provider(request)
        
        for attempt in range(settings.max_fallback_attempts if settings.fallback_enabled else 1):
            try:
                start_time = time.time()
                
                # Route to appropriate handler
                if provider == "g4f":
                    result = await self._call_g4f(request, model)
                else:
                    result = await self._call_litellm(request, model)
                
                # Record success
                latency = time.time() - start_time
                self.metrics[provider].record_success(latency)
                
                # Add metadata
                result.meta = Meta(
                    provider=provider,
                    actual_model=model,
                    response_time_ms=round(latency * 1000, 2),
                    fallback_used=attempt > 0,
                    providers_tried=providers_tried + [provider] if providers_tried else None,
                    cached=False
                )
                
                logger.info(
                    "completion_success",
                    provider=provider,
                    model=model,
                    latency_ms=round(latency * 1000, 2),
                    attempt=attempt + 1
                )
                
                return result
            
            except Exception as e:
                last_error = e
                providers_tried.append(provider)
                self.metrics[provider].record_error()
                
                logger.warning(
                    "provider_failed",
                    provider=provider,
                    error=str(e),
                    attempt=attempt + 1
                )
                
                # Try fallback if enabled
                if not settings.fallback_enabled or attempt >= settings.max_fallback_attempts - 1:
                    break
                
                # Select next provider
                available = [
                    p for p in self.get_available_providers()
                    if p not in providers_tried and self.metrics[p].is_healthy
                ]
                
                if not available:
                    break
                
                provider = available[0]
                _, model = self._get_default_model_for_provider(provider)
                
                # Brief delay before retry
                await asyncio.sleep(settings.retry_delay)
        
        # All attempts failed
        error_msg = f"All providers failed. Last error: {str(last_error)}"
        logger.error("all_providers_failed", providers_tried=providers_tried, error=str(last_error))
        raise Exception(error_msg)
    
    async def _call_g4f(
        self,
        request: ChatCompletionRequest,
        model: str
    ) -> ChatCompletionResponse:
        """Call g4f provider."""
        if not self.g4f_provider:
            raise Exception("g4f provider not initialized")
        
        return await self.g4f_provider.chat_completion(request, model)
    
    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=1, max=4),
        retry=retry_if_exception_type(Exception)
    )
    async def _call_litellm(
        self,
        request: ChatCompletionRequest,
        model: str
    ) -> ChatCompletionResponse:
        """Call LiteLLM provider with retry."""
        import litellm
        
        # Convert request to dict
        messages = [{"role": msg.role, "content": msg.content} for msg in request.messages]
        
        # Call LiteLLM
        response = await litellm.acompletion(
            model=model,
            messages=messages,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            top_p=request.top_p,
            timeout=settings.provider_timeout,
            stream=False
        )
        
        # Convert to our response format
        return ChatCompletionResponse(
            id=response.id,
            model=response.model,
            choices=[
                Choice(
                    index=choice.index,
                    message=MessageResponse(
                        role=choice.message.role,
                        content=choice.message.content or ""
                    ),
                    finish_reason=choice.finish_reason or "stop"
                )
                for choice in response.choices
            ],
            usage=Usage(
                prompt_tokens=response.usage.prompt_tokens if response.usage else 0,
                completion_tokens=response.usage.completion_tokens if response.usage else 0,
                total_tokens=response.usage.total_tokens if response.usage else 0
            )
        )
    
    async def chat_completion_stream(
        self,
        request: ChatCompletionRequest
    ) -> AsyncGenerator[str, None]:
        """
        Execute streaming chat completion.
        """
        provider, model = self._select_provider(request)
        
        try:
            start_time = time.time()
            
            # Route to appropriate handler
            if provider == "g4f":
                async for chunk in self._stream_g4f(request, model):
                    yield chunk
            else:
                async for chunk in self._stream_litellm(request, model):
                    yield chunk
            
            # Record success
            latency = time.time() - start_time
            self.metrics[provider].record_success(latency)
            
            logger.info(
                "stream_success",
                provider=provider,
                model=model,
                latency_ms=round(latency * 1000, 2)
            )
        
        except Exception as e:
            self.metrics[provider].record_error()
            logger.error("stream_error", provider=provider, error=str(e))
            
            # Send error chunk
            error_data = {
                "error": {
                    "message": str(e),
                    "type": "provider_error",
                    "provider": provider
                }
            }
            yield f"data: {json.dumps(error_data)}\n\n"
    
    async def _stream_g4f(
        self,
        request: ChatCompletionRequest,
        model: str
    ) -> AsyncGenerator[str, None]:
        """Stream from g4f provider."""
        if not self.g4f_provider:
            raise Exception("g4f provider not initialized")
        
        async for chunk in self.g4f_provider.chat_completion_stream(request, model):
            yield chunk
    
    async def _stream_litellm(
        self,
        request: ChatCompletionRequest,
        model: str
    ) -> AsyncGenerator[str, None]:
        """Stream from LiteLLM provider."""
        import litellm
        
        messages = [{"role": msg.role, "content": msg.content} for msg in request.messages]
        
        response = await litellm.acompletion(
            model=model,
            messages=messages,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            top_p=request.top_p,
            timeout=settings.provider_timeout,
            stream=True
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
    
    async def list_available_models(self) -> List[Dict[str, Any]]:
        """List all available models from all providers."""
        models = []
        
        # g4f models
        if settings.enable_g4f and self.g4f_provider:
            g4f_models = [
                {"id": "g4f/gpt-4o", "provider": "g4f", "capabilities": ["chat"], "context_window": 128000},
                {"id": "g4f/gpt-4o-mini", "provider": "g4f", "capabilities": ["chat"], "context_window": 128000},
                {"id": "g4f/claude-3.5-sonnet", "provider": "g4f", "capabilities": ["chat"], "context_window": 200000},
                {"id": "g4f/gemini-pro", "provider": "g4f", "capabilities": ["chat"], "context_window": 32000},
                {"id": "g4f/llama-3.3-70b", "provider": "g4f", "capabilities": ["chat"], "context_window": 8192},
            ]
            models.extend(g4f_models)
        
        # LiteLLM models
        if self.litellm_available:
            if settings.enable_groq and settings.groq_api_key:
                models.append({
                    "id": "groq/llama-3.3-70b-versatile",
                    "provider": "groq",
                    "capabilities": ["chat"],
                    "context_window": 8192,
                    "max_tokens": 8192
                })
            
            if settings.enable_cerebras and settings.cerebras_api_key:
                models.append({
                    "id": "cerebras/llama-3.3-70b",
                    "provider": "cerebras",
                    "capabilities": ["chat"],
                    "context_window": 8192,
                    "max_tokens": 8192
                })
            
            if settings.enable_gemini and settings.gemini_api_key:
                models.extend([
                    {
                        "id": "gemini/gemini-2.0-flash-exp",
                        "provider": "gemini",
                        "capabilities": ["chat"],
                        "context_window": 1000000
                    },
                    {
                        "id": "gemini/gemini-1.5-pro",
                        "provider": "gemini",
                        "capabilities": ["chat"],
                        "context_window": 2000000
                    }
                ])
            
            if settings.enable_openrouter and settings.openrouter_api_key:
                models.append({
                    "id": "openrouter/deepseek/deepseek-chat",
                    "provider": "openrouter",
                    "capabilities": ["chat"],
                    "context_window": 64000
                })
            
            if settings.enable_openai and settings.openai_api_key:
                models.extend([
                    {
                        "id": "gpt-4o",
                        "provider": "openai",
                        "capabilities": ["chat"],
                        "context_window": 128000
                    },
                    {
                        "id": "gpt-4o-mini",
                        "provider": "openai",
                        "capabilities": ["chat"],
                        "context_window": 128000
                    }
                ])
        
        return models
