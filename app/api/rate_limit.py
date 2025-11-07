from fastapi import APIRouter
from pydantic import BaseModel, Field
from app.services.rate_limiter import RateLimiter

router = APIRouter()

# Initialize rate limiter: 5 tokens capacity, 1 token per second refill
rate_limiter = RateLimiter(capacity=5, refill_rate=1)


class CheckRequest(BaseModel):
    """Request model for rate limit check"""
    client_id: str = Field(..., description="Unique client identifier")
    tokens: int = Field(1, gt=0, le=5, description="Number of tokens to consume")


class CheckResponse(BaseModel):
    """Response model for rate limit check"""
    allowed: bool


@router.post("/check", response_model=CheckResponse)
async def check_rate_limit(request: CheckRequest):
    """
    Check if a client request should be allowed based on rate limiting.

    Implements token bucket algorithm with per-client tracking:
    - Each client gets their own bucket with 5 tokens capacity
    - Tokens refill at 1 token per second
    - Returns allowed=true if tokens available, false otherwise

    Example:
    ```
    POST /check
    {
      "client_id": "user_123",
      "tokens": 1
    }
    ```
    """
    allowed = rate_limiter.consume(request.client_id, request.tokens)
    return CheckResponse(allowed=allowed)


@router.get("/status/{client_id}")
async def get_client_status(client_id: str):
    """
    Get the current token bucket status for a specific client.

    Useful for debugging and monitoring rate limit state.
    """
    return rate_limiter.get_client_status(client_id)
