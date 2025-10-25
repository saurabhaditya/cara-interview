import redis
import pickle
from typing import Optional, Any
from pymemcache.client.base import Client as MemcachedClient
from app.core.config import get_settings

settings = get_settings()


class RedisCache:
    """Redis cache service"""

    def __init__(self):
        self.client = redis.from_url(settings.REDIS_URL, decode_responses=False)

    def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        try:
            value = self.client.get(key)
            if value:
                return pickle.loads(value)
            return None
        except Exception as e:
            print(f"Redis get error: {e}")
            return None

    def set(self, key: str, value: Any, ttl: int = None) -> bool:
        """Set value in cache with optional TTL"""
        try:
            ttl = ttl or settings.CACHE_TTL
            serialized = pickle.dumps(value)
            self.client.setex(key, ttl, serialized)
            return True
        except Exception as e:
            print(f"Redis set error: {e}")
            return False

    def delete(self, key: str) -> bool:
        """Delete key from cache"""
        try:
            self.client.delete(key)
            return True
        except Exception as e:
            print(f"Redis delete error: {e}")
            return False

    def ping(self) -> bool:
        """Check Redis connection"""
        try:
            return self.client.ping()
        except Exception:
            return False


class MemcacheService:
    """Memcached cache service"""

    def __init__(self):
        self.client = MemcachedClient(
            (settings.MEMCACHED_HOST, settings.MEMCACHED_PORT),
            serializer=self._serialize,
            deserializer=self._deserialize
        )

    @staticmethod
    def _serialize(key, value):
        """Serialize value for storage"""
        return pickle.dumps(value), 1

    @staticmethod
    def _deserialize(key, value, flags):
        """Deserialize value from storage"""
        return pickle.loads(value)

    def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        try:
            return self.client.get(key)
        except Exception as e:
            print(f"Memcached get error: {e}")
            return None

    def set(self, key: str, value: Any, ttl: int = None) -> bool:
        """Set value in cache with optional TTL"""
        try:
            ttl = ttl or settings.CACHE_TTL
            self.client.set(key, value, expire=ttl)
            return True
        except Exception as e:
            print(f"Memcached set error: {e}")
            return False

    def delete(self, key: str) -> bool:
        """Delete key from cache"""
        try:
            self.client.delete(key)
            return True
        except Exception as e:
            print(f"Memcached delete error: {e}")
            return False


# Global cache instances
redis_cache = RedisCache()
memcache = MemcacheService()


def get_redis_cache() -> RedisCache:
    """Get Redis cache instance"""
    return redis_cache


def get_memcache() -> MemcacheService:
    """Get Memcached instance"""
    return memcache
