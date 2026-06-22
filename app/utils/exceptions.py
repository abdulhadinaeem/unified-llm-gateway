"""
Custom exceptions for the LLM gateway.
"""
from typing import Optional, Dict, Any


class LLMGatewayException(Exception):
    """Base exception for all gateway errors."""
    
    def __init__(
        self,
        message: str,
        error_type: str = "internal_error",
        status_code: int = 500,
        provider: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        self.message = message
        self.error_type = error_type
        self.status_code = status_code
        self.provider = provider
        self.details = details or {}
        super().__init__(self.message)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert exception to OpenAI-compatible error dict."""
        error_dict = {
            "error": {
                "message": self.message,
                "type": self.error_type,
                "code": self.error_type,
            }
        }
        
        if self.provider or self.details:
            error_dict["meta"] = {}
            if self.provider:
                error_dict["meta"]["provider"] = self.provider
            if self.details:
                error_dict["meta"].update(self.details)
        
        return error_dict


class RateLimitError(LLMGatewayException):
    """Raised when rate limit is exceeded."""
    
    def __init__(self, message: str = "Rate limit exceeded", provider: Optional[str] = None, **kwargs):
        super().__init__(
            message=message,
            error_type="rate_limit_exceeded",
            status_code=429,
            provider=provider,
            **kwargs
        )


class ProviderError(LLMGatewayException):
    """Raised when a provider fails."""
    
    def __init__(self, message: str, provider: Optional[str] = None, **kwargs):
        super().__init__(
            message=message,
            error_type="provider_error",
            status_code=502,
            provider=provider,
            **kwargs
        )


class AuthenticationError(LLMGatewayException):
    """Raised when authentication fails."""
    
    def __init__(self, message: str = "Invalid API key", **kwargs):
        super().__init__(
            message=message,
            error_type="authentication_error",
            status_code=401,
            **kwargs
        )


class ValidationError(LLMGatewayException):
    """Raised when request validation fails."""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(
            message=message,
            error_type="invalid_request_error",
            status_code=400,
            **kwargs
        )


class AllProvidersFailedError(LLMGatewayException):
    """Raised when all providers fail."""
    
    def __init__(self, message: str = "All providers failed", providers_tried: Optional[list] = None, **kwargs):
        details = kwargs.get("details", {})
        if providers_tried:
            details["providers_tried"] = providers_tried
        
        super().__init__(
            message=message,
            error_type="all_providers_failed",
            status_code=503,
            details=details,
            **kwargs
        )


class TimeoutError(LLMGatewayException):
    """Raised when request times out."""
    
    def __init__(self, message: str = "Request timeout", provider: Optional[str] = None, **kwargs):
        super().__init__(
            message=message,
            error_type="timeout_error",
            status_code=504,
            provider=provider,
            **kwargs
        )
