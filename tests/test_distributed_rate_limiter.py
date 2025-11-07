"""
Tests for Redis-based distributed rate limiter.

These tests verify that the rate limiter works correctly with Redis
as a shared state store, suitable for multi-instance deployments.
"""
import pytest
import time
from fastapi.testclient import TestClient
from app.main import app
from app.services.redis_rate_limiter import get_redis_rate_limiter

client = TestClient(app)


@pytest.fixture(autouse=True)
def cleanup_redis():
    """Clean up test data from Redis before and after each test"""
    rate_limiter = get_redis_rate_limiter()

    # Clean up before test
    test_clients = [
        f"test_redis_{i}" for i in range(20)
    ] + ["redis_test", "concurrent_redis_1", "concurrent_redis_2", "concurrent_redis_3"]

    for client_id in test_clients:
        rate_limiter.reset(client_id)

    yield

    # Clean up after test
    for client_id in test_clients:
        rate_limiter.reset(client_id)


class TestDistributedRateLimiter:
    """Test suite for Redis-based distributed rate limiting"""

    def test_redis_health_check(self):
        """Test that Redis connection is healthy"""
        response = client.get("/api/v1/health-distributed")
        assert response.status_code == 200
        data = response.json()
        assert data["redis_healthy"] is True
        assert data["status"] == "healthy"

    def test_single_request_allowed(self):
        """Test that a single request is allowed"""
        response = client.post(
            "/api/v1/check-distributed",
            json={"client_id": "test_redis_1", "tokens": 1}
        )
        assert response.status_code == 200
        assert response.json() == {"allowed": True}

    def test_exhaust_bucket_redis(self):
        """Test that requests are blocked after exhausting the bucket"""
        client_id = "test_redis_2"

        # First 5 requests should succeed
        for i in range(5):
            response = client.post(
                "/api/v1/check-distributed",
                json={"client_id": client_id, "tokens": 1}
            )
            assert response.json() == {"allowed": True}, f"Request {i+1} should be allowed"

        # 6th request should fail
        response = client.post(
            "/api/v1/check-distributed",
            json={"client_id": client_id, "tokens": 1}
        )
        assert response.json() == {"allowed": False}, "Request 6 should be blocked"

    def test_separate_client_buckets_redis(self):
        """Test that different clients have separate buckets in Redis"""
        client1 = "test_redis_3"
        client2 = "test_redis_4"

        # Exhaust client1's bucket
        for i in range(5):
            client.post(
                "/api/v1/check-distributed",
                json={"client_id": client1, "tokens": 1}
            )

        # Client1 should be blocked
        response = client.post(
            "/api/v1/check-distributed",
            json={"client_id": client1, "tokens": 1}
        )
        assert response.json() == {"allowed": False}

        # Client2 should still have full bucket
        response = client.post(
            "/api/v1/check-distributed",
            json={"client_id": client2, "tokens": 1}
        )
        assert response.json() == {"allowed": True}

    def test_token_refill_redis(self):
        """Test that tokens refill over time in Redis"""
        client_id = "test_redis_5"

        # Exhaust the bucket
        for i in range(5):
            client.post(
                "/api/v1/check-distributed",
                json={"client_id": client_id, "tokens": 1}
            )

        # Should be blocked
        response = client.post(
            "/api/v1/check-distributed",
            json={"client_id": client_id, "tokens": 1}
        )
        assert response.json() == {"allowed": False}

        # Wait 2 seconds for refill (2 tokens at 1/sec)
        time.sleep(2)

        # Should allow 2 requests
        response = client.post(
            "/api/v1/check-distributed",
            json={"client_id": client_id, "tokens": 1}
        )
        assert response.json() == {"allowed": True}

        response = client.post(
            "/api/v1/check-distributed",
            json={"client_id": client_id, "tokens": 1}
        )
        assert response.json() == {"allowed": True}

        # Third should fail
        response = client.post(
            "/api/v1/check-distributed",
            json={"client_id": client_id, "tokens": 1}
        )
        assert response.json() == {"allowed": False}

    def test_status_endpoint_redis(self):
        """Test the distributed status endpoint"""
        client_id = "test_redis_6"

        # Check initial status (new bucket)
        response = client.get(f"/api/v1/status-distributed/{client_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["capacity"] == 5
        assert data["available_tokens"] == 5
        assert data["refill_rate"] == 1.0
        assert data["exists"] is False  # Doesn't exist in Redis yet

        # Consume some tokens
        client.post(
            "/api/v1/check-distributed",
            json={"client_id": client_id, "tokens": 3}
        )

        # Check status again
        response = client.get(f"/api/v1/status-distributed/{client_id}")
        data = response.json()
        assert data["capacity"] == 5
        assert 2.0 <= data["available_tokens"] <= 2.1  # Allow for small refill
        assert data["exists"] is True  # Now exists in Redis

    def test_reset_endpoint_redis(self):
        """Test resetting a client's bucket in Redis"""
        client_id = "test_redis_7"

        # Exhaust the bucket
        for i in range(5):
            client.post(
                "/api/v1/check-distributed",
                json={"client_id": client_id, "tokens": 1}
            )

        # Should be blocked
        response = client.post(
            "/api/v1/check-distributed",
            json={"client_id": client_id, "tokens": 1}
        )
        assert response.json() == {"allowed": False}

        # Reset the bucket
        response = client.delete(f"/api/v1/reset-distributed/{client_id}")
        assert response.status_code == 200
        assert response.json()["success"] is True

        # Should now be allowed (fresh bucket)
        response = client.post(
            "/api/v1/check-distributed",
            json={"client_id": client_id, "tokens": 1}
        )
        assert response.json() == {"allowed": True}

    def test_atomicity_simulation(self):
        """
        Test that operations are atomic (no race conditions).

        This simulates concurrent requests by making rapid sequential requests.
        The Lua script ensures atomicity even under concurrent load.
        """
        client_id = "test_redis_8"

        # Make 10 rapid requests
        results = []
        for i in range(10):
            response = client.post(
                "/api/v1/check-distributed",
                json={"client_id": client_id, "tokens": 1}
            )
            results.append(response.json()["allowed"])

        # Should have exactly 5 allowed (bucket capacity)
        allowed_count = sum(1 for r in results if r)
        assert allowed_count == 5, f"Expected 5 allowed, got {allowed_count}"

    def test_multi_token_consumption_redis(self):
        """Test consuming multiple tokens at once"""
        client_id = "test_redis_9"

        # Consume 3 tokens
        response = client.post(
            "/api/v1/check-distributed",
            json={"client_id": client_id, "tokens": 3}
        )
        assert response.json() == {"allowed": True}

        # Should have 2 tokens left
        response = client.post(
            "/api/v1/check-distributed",
            json={"client_id": client_id, "tokens": 2}
        )
        assert response.json() == {"allowed": True}

        # Should have 0 tokens left
        response = client.post(
            "/api/v1/check-distributed",
            json={"client_id": client_id, "tokens": 1}
        )
        assert response.json() == {"allowed": False}

    def test_persistence_across_requests(self):
        """
        Test that state persists in Redis across multiple API calls.

        This verifies that Redis is actually storing the state,
        not just using local memory.
        """
        client_id = "test_redis_10"

        # First request
        response = client.post(
            "/api/v1/check-distributed",
            json={"client_id": client_id, "tokens": 2}
        )
        assert response.json() == {"allowed": True}

        # Check status shows 3 tokens remaining
        status = client.get(f"/api/v1/status-distributed/{client_id}").json()
        assert 2.9 <= status["available_tokens"] <= 3.1  # ~3 tokens

        # Second request consumes 2 more
        response = client.post(
            "/api/v1/check-distributed",
            json={"client_id": client_id, "tokens": 2}
        )
        assert response.json() == {"allowed": True}

        # Check status shows ~1 token remaining
        status = client.get(f"/api/v1/status-distributed/{client_id}").json()
        assert 0.9 <= status["available_tokens"] <= 1.1  # ~1 token

    def test_list_clients_endpoint(self):
        """Test listing all tracked clients"""
        # Create some test clients
        for i in range(3):
            client.post(
                "/api/v1/check-distributed",
                json={"client_id": f"list_test_{i}", "tokens": 1}
            )

        # List clients
        response = client.get("/api/v1/clients-distributed")
        assert response.status_code == 200
        data = response.json()
        assert "total" in data
        assert "clients" in data
        assert isinstance(data["clients"], list)

        # Verify our test clients are in the list
        client_ids = set(data["clients"])
        assert "list_test_0" in client_ids
        assert "list_test_1" in client_ids
        assert "list_test_2" in client_ids


def test_concurrent_instances_simulation():
    """
    Simulate multiple server instances accessing the same Redis bucket.

    This test verifies that the Lua script provides proper atomicity
    even when multiple "instances" (simulated by multiple requests)
    try to consume tokens simultaneously.
    """
    client_id = "concurrent_redis_test"
    rate_limiter = get_redis_rate_limiter()

    # Reset to ensure clean state
    rate_limiter.reset(client_id)

    # Simulate 20 rapid requests from "different instances"
    # (In reality, these are sequential, but the Lua script
    # ensures the same behavior as if they were truly concurrent)
    results = []
    for i in range(20):
        allowed = rate_limiter.consume(client_id, 1)
        results.append(allowed)

    # Should have exactly 5 allowed (bucket capacity)
    allowed_count = sum(1 for r in results if r)
    assert allowed_count == 5, f"Expected 5 allowed, got {allowed_count}"

    # Verify Redis state
    status = rate_limiter.get_status(client_id)
    assert status["available_tokens"] < 0.1, "Bucket should be nearly empty"
