"""
Distributed rate limiting API using Redis.

This endpoint works across multiple server instances by using Redis
as a shared state store with atomic Lua script operations.
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from app.services.redis_rate_limiter import get_redis_rate_limiter, RedisRateLimiter

router = APIRouter()


class CheckRequest(BaseModel):
    """Request model for distributed rate limit check"""
    client_id: str = Field(..., description="Unique client identifier")
    tokens: int = Field(1, gt=0, le=5, description="Number of tokens to consume")


class CheckResponse(BaseModel):
    """Response model for rate limit check"""
    allowed: bool


class StatusResponse(BaseModel):
    """Response model for bucket status"""
    capacity: int
    available_tokens: float
    refill_rate: float
    exists: bool = True


@router.post("/check-distributed", response_model=CheckResponse)
async def check_rate_limit_distributed(
    request: CheckRequest,
    rate_limiter: RedisRateLimiter = Depends(get_redis_rate_limiter)
):
    """
    Check if a client request should be allowed (distributed version).

    This endpoint uses Redis for state storage, allowing multiple
    server instances to share rate limit state.

    Key features:
    - **Atomic operations**: Uses Lua scripts for race-free token consumption
    - **Multi-instance support**: Works correctly with multiple servers
    - **Distributed state**: All servers see the same rate limit state
    - **Fail-open**: If Redis is down, requests are allowed

    Example:
    ```
    POST /check-distributed
    {
      "client_id": "user_123",
      "tokens": 1
    }
    ```

    Response:
    ```
    {
      "allowed": true
    }
    ```
    """
    allowed = rate_limiter.consume(request.client_id, request.tokens)
    return CheckResponse(allowed=allowed)


@router.get("/status-distributed/{client_id}")
async def get_client_status_distributed(
    client_id: str,
    rate_limiter: RedisRateLimiter = Depends(get_redis_rate_limiter)
):
    """
    Get the current token bucket status for a specific client (distributed).

    This shows the current state stored in Redis, which is shared
    across all server instances.

    Useful for:
    - Debugging rate limit issues
    - Monitoring client token usage
    - Admin dashboards
    """
    return rate_limiter.get_status(client_id)


@router.delete("/reset-distributed/{client_id}")
async def reset_client_bucket_distributed(
    client_id: str,
    rate_limiter: RedisRateLimiter = Depends(get_redis_rate_limiter)
):
    """
    Reset a client's token bucket (admin endpoint).

    This deletes the bucket from Redis, so the next request will
    start with a fresh bucket.

    Useful for:
    - Testing
    - Admin operations (unbanning a client)
    - Clearing rate limit state
    """
    success = rate_limiter.reset(client_id)
    return {"success": success, "client_id": client_id}


@router.get("/clients-distributed")
async def list_all_clients_distributed(
    rate_limiter: RedisRateLimiter = Depends(get_redis_rate_limiter)
):
    """
    List all clients currently tracked in Redis.

    ⚠️ Warning: This can be slow with many clients.
    Use for debugging/admin purposes only.
    """
    clients = rate_limiter.get_all_clients()
    return {
        "total": len(clients),
        "clients": clients[:100]  # Limit to first 100 for safety
    }


@router.get("/health-distributed")
async def health_check_distributed(
    rate_limiter: RedisRateLimiter = Depends(get_redis_rate_limiter)
):
    """
    Check if Redis connection is healthy.

    Returns:
    - healthy: true if Redis is accessible
    - healthy: false if Redis connection failed
    """
    healthy = rate_limiter.health_check()
    return {
        "service": "distributed-rate-limiter",
        "redis_healthy": healthy,
        "status": "healthy" if healthy else "degraded"
    }
