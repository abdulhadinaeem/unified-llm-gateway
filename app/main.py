"""
Unified LLM Gateway - FastAPI Application Entry Point
Provides OpenAI-compatible API for multiple LLM providers with intelligent routing and fallback.
"""
import time
from contextlib import asynccontextmanager
from typing import Optional

import structlog
from fastapi import FastAPI, Request, HTTPException, Depends, Header
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from app.core.config import settings
from app.core.router import LLMRouter
from app.models import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    ErrorResponse,
    HealthResponse,
    ModelList,
    ModelInfo
)

# Configure structured logging
structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.stdlib.add_log_level,
        structlog.processors.JSONRenderer()
    ]
)
logger = structlog.get_logger()

# Rate limiter
limiter = Limiter(key_func=get_remote_address)

# Global router instance
llm_router: Optional[LLMRouter] = None
app_start_time = time.time()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    global llm_router
    
    logger.info("Starting Unified LLM Gateway", version=settings.api_version)
    
    # Initialize LLM router
    llm_router = LLMRouter()
    await llm_router.initialize()
    
    logger.info("Gateway ready", providers=llm_router.get_available_providers())
    
    yield
    
    # Cleanup
    logger.info("Shutting down gateway")
    if llm_router:
        await llm_router.cleanup()


# Create FastAPI app
app = FastAPI(
    title=settings.api_title,
    version=settings.api_version,
    description="Unified LLM Gateway with intelligent routing across multiple providers",
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
)

# Add rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Dependency: API Key Authentication
async def verify_api_key(authorization: Optional[str] = Header(None)) -> str:
    """Verify API key from Authorization header."""
    if not settings.api_key_list:
        # No API keys configured, allow all requests
        return "no-auth"
    
    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="Missing Authorization header"
        )
    
    # Support both "Bearer <key>" and raw key
    api_key = authorization.replace("Bearer ", "").strip()
    
    if api_key not in settings.api_key_list:
        raise HTTPException(
            status_code=401,
            detail="Invalid API key"
        )
    
    return api_key


# Middleware: Request logging
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all requests with timing."""
    start_time = time.time()
    
    # Log request
    logger.info(
        "request_started",
        method=request.method,
        path=request.url.path,
        client=request.client.host if request.client else None
    )
    
    response = await call_next(request)
    
    # Log response
    duration_ms = (time.time() - start_time) * 1000
    logger.info(
        "request_completed",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        duration_ms=round(duration_ms, 2)
    )
    
    return response


# Routes
@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": settings.api_title,
        "version": settings.api_version,
        "status": "operational",
        "endpoints": {
            "chat": "/v1/chat/completions",
            "models": "/v1/models",
            "health": "/health"
        }
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint with provider status."""
    if not llm_router:
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "message": "Router not initialized"
            }
        )
    
    provider_status = await llm_router.get_provider_health()
    healthy_count = sum(1 for p in provider_status.values() if p.get("healthy", False))
    
    status = "healthy" if healthy_count > 0 else "unhealthy"
    if 0 < healthy_count < len(provider_status):
        status = "degraded"
    
    return HealthResponse(
        status=status,
        version=settings.api_version,
        providers=provider_status,
        redis_connected=llm_router.redis_available,
        uptime_seconds=round(time.time() - app_start_time, 2)
    )


@app.get("/v1/models", response_model=ModelList)
async def list_models(api_key: str = Depends(verify_api_key)):
    """List available models from all providers."""
    if not llm_router:
        raise HTTPException(status_code=503, detail="Router not initialized")
    
    models = await llm_router.list_available_models()
    
    model_infos = [
        ModelInfo(
            id=model["id"],
            owned_by=model["provider"],
            provider=model["provider"],
            capabilities=model.get("capabilities", ["chat"]),
            context_window=model.get("context_window"),
            max_tokens=model.get("max_tokens")
        )
        for model in models
    ]
    
    return ModelList(data=model_infos)


@app.post("/v1/chat/completions")
@limiter.limit(f"{settings.rate_limit_per_minute}/minute")
async def chat_completions(
    request: Request,
    body: ChatCompletionRequest,
    api_key: str = Depends(verify_api_key)
):
    """
    OpenAI-compatible chat completions endpoint.
    
    Supports model routing via:
    - "auto" - intelligent provider selection
    - "groq/llama-3.3-70b" - specific provider/model
    - "g4f/gpt-4o" - g4f provider with specific model
    """
    if not llm_router:
        raise HTTPException(status_code=503, detail="Router not initialized")
    
    start_time = time.time()
    
    try:
        # Handle streaming
        if body.stream:
            async def stream_generator():
                try:
                    async for chunk in llm_router.chat_completion_stream(body):
                        yield chunk
                except Exception as e:
                    logger.error("streaming_error", error=str(e))
                    error_chunk = f'data: {{"error": "{str(e)}"}}\n\n'
                    yield error_chunk
            
            return StreamingResponse(
                stream_generator(),
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                }
            )
        
        # Non-streaming response
        response = await llm_router.chat_completion(body)
        
        # Add timing metadata
        if response.meta:
            response.meta.response_time_ms = round((time.time() - start_time) * 1000, 2)
        
        return response
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("completion_error", error=str(e), model=body.model)
        
        error_response = ErrorResponse(
            error={
                "message": str(e),
                "type": "gateway_error",
                "code": "internal_error"
            },
            meta={
                "model_requested": body.model,
                "timestamp": int(time.time())
            }
        )
        
        return JSONResponse(
            status_code=500,
            content=error_response.model_dump()
        )


# Error handlers
@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    """Handle 404 errors."""
    return JSONResponse(
        status_code=404,
        content={
            "error": {
                "message": f"Endpoint not found: {request.url.path}",
                "type": "not_found",
                "code": "not_found"
            }
        }
    )


@app.exception_handler(500)
async def internal_error_handler(request: Request, exc):
    """Handle internal errors."""
    logger.error("internal_error", error=str(exc))
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "message": "Internal server error",
                "type": "internal_error",
                "code": "internal_error"
            }
        }
    )


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        log_level=settings.log_level.lower()
    )
