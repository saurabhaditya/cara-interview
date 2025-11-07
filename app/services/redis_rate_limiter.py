"""
Redis-based distributed rate limiter using Token Bucket algorithm.

This implementation uses Redis for shared state across multiple server instances,
with Lua scripts for atomic operations to prevent race conditions.
"""
import time
from typing import Optional
import redis
from app.core.config import get_settings

settings = get_settings()


class RedisRateLimiter:
    """
    Distributed rate limiter using Redis for state storage.

    Uses Lua scripts to ensure atomicity of token bucket operations
    across multiple server instances.
    """

    # Lua script for atomic token consumption
    # This ensures race-free operations when multiple servers access same client
    CONSUME_SCRIPT = """
    local key = KEYS[1]
    local capacity = tonumber(ARGV[1])
    local refill_rate = tonumber(ARGV[2])
    local tokens_requested = tonumber(ARGV[3])
    local now = tonumber(ARGV[4])

    -- Get current bucket state
    local bucket = redis.call('HMGET', key, 'tokens', 'last_refill')
    local tokens = tonumber(bucket[1])
    local last_refill = tonumber(bucket[2])

    -- Initialize bucket if it doesn't exist
    if not tokens then
        tokens = capacity
        last_refill = now
    end

    -- Calculate refill
    local time_passed = now - last_refill
    local tokens_to_add = time_passed * refill_rate

    if tokens_to_add > 0 then
        tokens = math.min(tokens + tokens_to_add, capacity)
        last_refill = now
    end

    -- Try to consume tokens
    if tokens >= tokens_requested then
        tokens = tokens - tokens_requested

        -- Update bucket state
        redis.call('HSET', key, 'tokens', tokens, 'last_refill', last_refill)
        redis.call('EXPIRE', key, 3600)  -- Expire after 1 hour of inactivity

        return {1, tokens}  -- Success, return remaining tokens
    else
        -- Update last_refill even on failure (for accurate refill calculation)
        redis.call('HSET', key, 'tokens', tokens, 'last_refill', last_refill)
        redis.call('EXPIRE', key, 3600)

        return {0, tokens}  -- Failure, return current tokens
    end
    """

    def __init__(self, capacity: int = 5, refill_rate: float = 1.0):
        """
        Initialize Redis-based rate limiter.

        Args:
            capacity: Maximum tokens per bucket
            refill_rate: Tokens added per second
        """
        self.capacity = capacity
        self.refill_rate = refill_rate

        # Create Redis client
        self.redis_client = redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5
        )

        # Register Lua script
        self.consume_script = self.redis_client.register_script(self.CONSUME_SCRIPT)

    def _get_key(self, client_id: str) -> str:
        """Generate Redis key for client's bucket"""
        return f"rate_limit:bucket:{client_id}"

    def consume(self, client_id: str, tokens: int = 1) -> bool:
        """
        Try to consume tokens for a client atomically.

        Uses Lua script to ensure atomicity across multiple server instances.

        Args:
            client_id: Unique client identifier
            tokens: Number of tokens to consume

        Returns:
            True if tokens were consumed, False if rate limited
        """
        try:
            key = self._get_key(client_id)
            now = time.time()

            # Execute Lua script atomically
            # Returns: [success (0 or 1), remaining_tokens]
            result = self.consume_script(
                keys=[key],
                args=[self.capacity, self.refill_rate, tokens, now]
            )

            success = bool(result[0])
            return success

        except redis.RedisError as e:
            # Log error but fail open (allow request) to prevent Redis outage
            # from blocking all traffic
            print(f"Redis error in rate limiter: {e}")
            return True  # Fail open

    def get_status(self, client_id: str) -> dict:
        """
        Get current status of a client's bucket.

        Args:
            client_id: Unique client identifier

        Returns:
            Dictionary with capacity, available_tokens, refill_rate
        """
        try:
            key = self._get_key(client_id)
            bucket = self.redis_client.hgetall(key)

            if not bucket:
                # Bucket doesn't exist yet
                return {
                    "capacity": self.capacity,
                    "available_tokens": self.capacity,
                    "refill_rate": self.refill_rate,
                    "exists": False
                }

            tokens = float(bucket.get('tokens', self.capacity))
            last_refill = float(bucket.get('last_refill', time.time()))

            # Calculate current tokens with refill
            now = time.time()
            time_passed = now - last_refill
            tokens_to_add = time_passed * self.refill_rate
            current_tokens = min(tokens + tokens_to_add, self.capacity)

            return {
                "capacity": self.capacity,
                "available_tokens": current_tokens,
                "refill_rate": self.refill_rate,
                "exists": True,
                "last_refill_seconds_ago": time_passed
            }

        except redis.RedisError as e:
            print(f"Redis error getting status: {e}")
            return {
                "capacity": self.capacity,
                "available_tokens": self.capacity,
                "refill_rate": self.refill_rate,
                "error": str(e)
            }

    def reset(self, client_id: str) -> bool:
        """
        Reset a client's bucket (useful for testing or admin operations).

        Args:
            client_id: Unique client identifier

        Returns:
            True if reset successful
        """
        try:
            key = self._get_key(client_id)
            self.redis_client.delete(key)
            return True
        except redis.RedisError as e:
            print(f"Redis error resetting bucket: {e}")
            return False

    def get_all_clients(self) -> list:
        """
        Get list of all clients currently tracked.

        Warning: This can be slow with many clients. Use for debugging only.

        Returns:
            List of client IDs
        """
        try:
            pattern = "rate_limit:bucket:*"
            keys = self.redis_client.keys(pattern)
            # Extract client_id from keys
            return [key.replace("rate_limit:bucket:", "") for key in keys]
        except redis.RedisError as e:
            print(f"Redis error getting clients: {e}")
            return []

    def health_check(self) -> bool:
        """
        Check if Redis connection is healthy.

        Returns:
            True if Redis is accessible
        """
        try:
            self.redis_client.ping()
            return True
        except redis.RedisError:
            return False


# Global instance (shared across requests)
# This ensures Lua scripts are registered once
_redis_rate_limiter_instance: Optional[RedisRateLimiter] = None


def get_redis_rate_limiter() -> RedisRateLimiter:
    """
    Get or create the global RedisRateLimiter instance.

    This ensures we reuse the same Redis connection pool and
    registered Lua scripts across all requests.
    """
    global _redis_rate_limiter_instance

    if _redis_rate_limiter_instance is None:
        _redis_rate_limiter_instance = RedisRateLimiter(
            capacity=5,
            refill_rate=1.0
        )

    return _redis_rate_limiter_instance
