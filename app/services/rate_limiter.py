from typing import Dict
from app.models.bucket import TokenBucket


class RateLimiter:
    """Per-client rate limiter using token bucket algorithm"""

    def __init__(self, capacity: int, refill_rate: int):
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.buckets: Dict[str, TokenBucket] = {}

    def consume(self, client_id: str, tokens: int) -> bool:
        """
        Try to consume tokens for a specific client.
        Creates a new bucket if client_id doesn't exist.

        Args:
            client_id: Unique identifier for the client
            tokens: Number of tokens to consume

        Returns:
            True if tokens were consumed, False if rate limited
        """
        if client_id not in self.buckets:
            self.buckets[client_id] = TokenBucket(self.capacity, self.refill_rate)

        return self.buckets[client_id].consume(tokens)

    def get_client_status(self, client_id: str) -> dict:
        """Get current status of a client's bucket"""
        if client_id not in self.buckets:
            return {
                "capacity": self.capacity,
                "available_tokens": self.capacity,
                "refill_rate": self.refill_rate
            }

        bucket = self.buckets[client_id]
        bucket.refill()  # Ensure tokens are up to date
        return {
            "capacity": bucket.capacity,
            "available_tokens": bucket.tokens,
            "refill_rate": bucket.refill_rate
        }
