from fastapi import APIRouter, Depends
from typing import Dict, Any
from app.services.cache import get_redis_cache, get_memcache, RedisCache, MemcacheService
import time

router = APIRouter()


@router.post("/cache/redis/set")
async def set_redis_value(
    key: str,
    value: str,
    ttl: int = 300,
    cache: RedisCache = Depends(get_redis_cache)
) -> Dict[str, Any]:
    """
    Set a value in Redis cache.

    Demonstrates:
    - Writing to Redis
    - TTL configuration
    - Error handling
    """
    success = cache.set(key, value, ttl)
    return {
        "success": success,
        "key": key,
        "value": value,
        "ttl": ttl,
        "cache_type": "redis"
    }


@router.get("/cache/redis/get/{key}")
async def get_redis_value(
    key: str,
    cache: RedisCache = Depends(get_redis_cache)
) -> Dict[str, Any]:
    """
    Get a value from Redis cache.

    Demonstrates:
    - Reading from Redis
    - Cache miss handling
    """
    value = cache.get(key)
    return {
        "key": key,
        "value": value,
        "found": value is not None,
        "cache_type": "redis"
    }


@router.delete("/cache/redis/delete/{key}")
async def delete_redis_value(
    key: str,
    cache: RedisCache = Depends(get_redis_cache)
) -> Dict[str, Any]:
    """Delete a value from Redis cache."""
    success = cache.delete(key)
    return {
        "success": success,
        "key": key,
        "cache_type": "redis"
    }


@router.post("/cache/memcached/set")
async def set_memcached_value(
    key: str,
    value: str,
    ttl: int = 300,
    cache: MemcacheService = Depends(get_memcache)
) -> Dict[str, Any]:
    """
    Set a value in Memcached.

    Demonstrates:
    - Writing to Memcached
    - TTL configuration
    """
    success = cache.set(key, value, ttl)
    return {
        "success": success,
        "key": key,
        "value": value,
        "ttl": ttl,
        "cache_type": "memcached"
    }


@router.get("/cache/memcached/get/{key}")
async def get_memcached_value(
    key: str,
    cache: MemcacheService = Depends(get_memcache)
) -> Dict[str, Any]:
    """
    Get a value from Memcached.

    Demonstrates:
    - Reading from Memcached
    - Cache miss handling
    """
    value = cache.get(key)
    return {
        "key": key,
        "value": value,
        "found": value is not None,
        "cache_type": "memcached"
    }


@router.delete("/cache/memcached/delete/{key}")
async def delete_memcached_value(
    key: str,
    cache: MemcacheService = Depends(get_memcache)
) -> Dict[str, Any]:
    """Delete a value from Memcached."""
    success = cache.delete(key)
    return {
        "success": success,
        "key": key,
        "cache_type": "memcached"
    }


@router.get("/cache/compare")
async def compare_caches(
    redis_cache: RedisCache = Depends(get_redis_cache),
    memcache: MemcacheService = Depends(get_memcache)
) -> Dict[str, Any]:
    """
    Compare performance between Redis and Memcached.

    Demonstrates:
    - Performance benchmarking
    - Using multiple cache backends
    - Distributed systems comparison
    """
    test_data = {"message": "performance test", "timestamp": time.time()}

    # Test Redis
    redis_start = time.perf_counter()
    redis_cache.set("perf_test", test_data, ttl=60)
    redis_write_time = time.perf_counter() - redis_start

    redis_start = time.perf_counter()
    redis_result = redis_cache.get("perf_test")
    redis_read_time = time.perf_counter() - redis_start

    # Test Memcached
    memcache_start = time.perf_counter()
    memcache.set("perf_test", test_data, ttl=60)
    memcache_write_time = time.perf_counter() - memcache_start

    memcache_start = time.perf_counter()
    memcache_result = memcache.get("perf_test")
    memcache_read_time = time.perf_counter() - memcache_start

    return {
        "redis": {
            "write_time_ms": round(redis_write_time * 1000, 3),
            "read_time_ms": round(redis_read_time * 1000, 3),
            "data_retrieved": redis_result is not None
        },
        "memcached": {
            "write_time_ms": round(memcache_write_time * 1000, 3),
            "read_time_ms": round(memcache_read_time * 1000, 3),
            "data_retrieved": memcache_result is not None
        }
    }
