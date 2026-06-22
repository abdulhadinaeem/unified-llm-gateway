"""
Configuration management using Pydantic Settings.
Loads from environment variables and .env file.
"""
from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # API Configuration
    api_title: str = "Unified LLM Gateway"
    api_version: str = "1.0.0"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    debug: bool = False
    log_level: str = "INFO"
    
    # Security
    api_keys: str = ""  # Comma-separated
    cors_origins: str = "*"
    
    # Redis
    redis_url: str = "redis://localhost:6379/0"
    redis_enabled: bool = True
    
    # Rate Limiting
    rate_limit_per_minute: int = 60
    rate_limit_per_day: int = 5000
    
    # Provider API Keys
    groq_api_key: str = ""
    cerebras_api_key: str = ""
    gemini_api_key: str = ""
    openrouter_api_key: str = ""
    together_api_key: str = ""
    deepseek_api_key: str = ""
    fireworks_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    
    # Provider Toggle
    enable_g4f: bool = True
    enable_groq: bool = True
    enable_cerebras: bool = True
    enable_gemini: bool = True
    enable_openrouter: bool = True
    enable_together: bool = True
    enable_deepseek: bool = True
    enable_fireworks: bool = True
    enable_openai: bool = True
    enable_anthropic: bool = True
    
    # Routing Configuration
    fallback_enabled: bool = True
    max_fallback_attempts: int = 3
    
    # Timeouts (seconds)
    provider_timeout: int = 90
    
    # Retry Configuration
    retry_delay: float = 1.0
    
    # Defaults
    default_provider: str = "auto"
    
    # Caching
    enable_cache: bool = True
    cache_ttl: int = 3600
    
    # Timeouts
    request_timeout: int = 30
    provider_health_check_interval: int = 30
    
    # Retry
    max_retries: int = 3
    retry_backoff_base: int = 2
    
    # Features
    enable_streaming: bool = True
    enable_metrics: bool = True
    metrics_port: int = 9090
    
    @property
    def api_key_list(self) -> List[str]:
        """Parse comma-separated API keys."""
        if not self.api_keys:
            return []
        return [key.strip() for key in self.api_keys.split(",") if key.strip()]
    
    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins."""
        if self.cors_origins == "*":
            return ["*"]
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
    
    def get_provider_key(self, provider: str) -> Optional[str]:
        """Get API key for a specific provider."""
        key_map = {
            "groq": self.groq_api_key,
            "cerebras": self.cerebras_api_key,
            "gemini": self.gemini_api_key,
            "openrouter": self.openrouter_api_key,
            "together": self.together_api_key,
            "deepseek": self.deepseek_api_key,
            "fireworks": self.fireworks_api_key,
            "openai": self.openai_api_key,
            "anthropic": self.anthropic_api_key,
        }
        return key_map.get(provider.lower()) or None
    
    def is_provider_enabled(self, provider: str) -> bool:
        """Check if a provider is enabled."""
        enabled_map = {
            "g4f": self.enable_g4f,
            "groq": self.enable_groq,
            "cerebras": self.enable_cerebras,
            "gemini": self.enable_gemini,
            "openrouter": self.enable_openrouter,
            "together": self.enable_together,
            "deepseek": self.enable_deepseek,
            "fireworks": self.enable_fireworks,
            "openai": self.enable_openai,
            "anthropic": self.enable_anthropic,
        }
        return enabled_map.get(provider.lower(), False)


# Global settings instance
settings = Settings()
