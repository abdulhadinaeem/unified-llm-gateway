"""
Redis-based caching and rate limiting utilities.
"""
import json
import hashlib
from typing import Optional, Any
import redis.asyncio as redis
from app.core.config import settings
from app.utils.logging import get_logger

logger = get_logger(__name__)


class CacheManager:
    """Manages Redis connections and caching operations."""
    
    def __init__(self):
        self.redis_client: Optional[redis.Redis] = None
        self.enabled = settings.redis_enabled
    
    async def connect(self):
        """Connect to Redis."""
        if not self.enabled:
            logger.info("Redis disabled, caching unavailable")
            return
        
        try:
            self.redis_client = await redis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True
            )
            await self.redis_client.ping()
            logger.info("Connected to Redis", url=settings.redis_url)
        except Exception as e:
            logger.warning("Failed to connect to Redis, caching disabled", error=str(e))
            self.redis_client = None
            self.enabled = False
    
    async def close(self):
        """Close Redis connection."""
        if self.redis_client:
            await self.redis_client.close()
            logger.info("Redis connection closed")
    
    def _generate_cache_key(self, prefix: str, data: dict) -> str:
        """Generate a cache key from request data."""
        # Create deterministic hash from request parameters
        cache_data = json.dumps(data, sort_keys=True)
        hash_key = hashlib.sha256(cache_data.encode()).hexdigest()[:16]
        return f"{prefix}:{hash_key}"
    
    async def get_cached_response(self, request_data: dict) -> Optional[dict]:
        """Get cached response for a request."""
        if not self.enabled or not settings.enable_cache:
            return None
        
        try:
            key = self._generate_cache_key("response", request_data)
            cached = await self.redis_client.get(key)
            
            if cached:
                logger.debug("Cache hit", key=key)
                return json.loads(cached)
            
            logger.debug("Cache miss", key=key)
            return None
        except Exception as e:
            logger.warning("Cache retrieval failed", error=str(e))
            return None
    
    async def cache_response(self, request_data: dict, response: dict, ttl: Optional[int] = None):
        """Cache a response."""
        if not self.enabled or not settings.enable_cache:
            return
        
        try:
            key = self._generate_cache_key("response", request_data)
            ttl = ttl or settings.cache_ttl
            
            await self.redis_client.setex(
                key,
                ttl,
                json.dumps(response)
            )
            logger.debug("Response cached", key=key, ttl=ttl)
        except Exception as e:
            logger.warning("Cache storage failed", error=str(e))
    
    async def increment_rate_limit(self, api_key: str, window: str = "minute") -> int:
        """Increment rate limit counter and return current count."""
        if not self.enabled:
            return 0
        
        try:
            import time
            current_window = int(time.time() / (60 if window == "minute" else 86400))
            key = f"ratelimit:{api_key}:{window}:{current_window}"
            
            count = await self.redis_client.incr(key)
            
            if count == 1:
                # Set expiry on first request in window
                ttl = 120 if window == "minute" else 172800  # 2x window for safety
                await self.redis_client.expire(key, ttl)
            
            return count
        except Exception as e:
            logger.warning("Rate limit tracking failed", error=str(e))
            return 0
    
    async def check_rate_limit(self, api_key: str) -> tuple[bool, dict]:
        """
        Check if rate limit is exceeded.
        Returns (is_allowed, info_dict)
        """
        if not self.enabled:
            return True, {}
        
        try:
            minute_count = await self.increment_rate_limit(api_key, "minute")
            day_count = await self.increment_rate_limit(api_key, "day")
            
            minute_exceeded = minute_count > settings.rate_limit_per_minute
            day_exceeded = day_count > settings.rate_limit_per_day
            
            info = {
                "requests_minute": minute_count,
                "limit_minute": settings.rate_limit_per_minute,
                "requests_day": day_count,
                "limit_day": settings.rate_limit_per_day,
            }
            
            if minute_exceeded or day_exceeded:
                return False, info
            
            return True, info
        except Exception as e:
            logger.warning("Rate limit check failed", error=str(e))
            return True, {}
    
    async def track_provider_usage(self, provider: str, tokens: int):
        """Track token usage per provider."""
        if not self.enabled:
            return
        
        try:
            import time
            today = time.strftime("%Y-%m-%d")
            key = f"usage:{provider}:{today}"
            
            await self.redis_client.incrby(key, tokens)
            await self.redis_client.expire(key, 172800)  # 2 days
        except Exception as e:
            logger.warning("Usage tracking failed", error=str(e))
    
    async def get_provider_usage(self, provider: str) -> int:
        """Get today's token usage for a provider."""
        if not self.enabled:
            return 0
        
        try:
            import time
            today = time.strftime("%Y-%m-%d")
            key = f"usage:{provider}:{today}"
            
            usage = await self.redis_client.get(key)
            return int(usage) if usage else 0
        except Exception as e:
            logger.warning("Usage retrieval failed", error=str(e))
            return 0


# Global cache manager instance
cache_manager = CacheManager()
