import pytest
import time
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


class TestRateLimiter:
    """Test suite for per-client rate limiting"""

    def test_single_request_allowed(self):
        """Test that a single request is allowed"""
        response = client.post(
            "/api/v1/check",
            json={"client_id": "test_user_1", "tokens": 1}
        )
        assert response.status_code == 200
        assert response.json() == {"allowed": True}

    def test_exhaust_bucket(self):
        """Test that requests are blocked after exhausting the bucket"""
        client_id = "test_user_2"

        # First 5 requests should succeed (bucket capacity = 5)
        for i in range(5):
            response = client.post(
                "/api/v1/check",
                json={"client_id": client_id, "tokens": 1}
            )
            assert response.status_code == 200
            assert response.json() == {"allowed": True}, f"Request {i+1} should be allowed"

        # 6th request should fail
        response = client.post(
            "/api/v1/check",
            json={"client_id": client_id, "tokens": 1}
        )
        assert response.status_code == 200
        assert response.json() == {"allowed": False}, "Request 6 should be blocked"

    def test_separate_client_buckets(self):
        """Test that different clients have separate token buckets"""
        client1 = "test_user_3"
        client2 = "test_user_4"

        # Exhaust client1's bucket
        for i in range(5):
            response = client.post(
                "/api/v1/check",
                json={"client_id": client1, "tokens": 1}
            )
            assert response.json() == {"allowed": True}

        # Client1 should be blocked
        response = client.post(
            "/api/v1/check",
            json={"client_id": client1, "tokens": 1}
        )
        assert response.json() == {"allowed": False}

        # Client2 should still have full bucket
        response = client.post(
            "/api/v1/check",
            json={"client_id": client2, "tokens": 1}
        )
        assert response.json() == {"allowed": True}

    def test_consume_multiple_tokens(self):
        """Test consuming multiple tokens at once"""
        client_id = "test_user_5"

        # Consume 3 tokens
        response = client.post(
            "/api/v1/check",
            json={"client_id": client_id, "tokens": 3}
        )
        assert response.status_code == 200
        assert response.json() == {"allowed": True}

        # Should have 2 tokens left
        response = client.post(
            "/api/v1/check",
            json={"client_id": client_id, "tokens": 2}
        )
        assert response.json() == {"allowed": True}

        # Should have 0 tokens left, next request fails
        response = client.post(
            "/api/v1/check",
            json={"client_id": client_id, "tokens": 1}
        )
        assert response.json() == {"allowed": False}

    def test_token_refill(self):
        """Test that tokens refill over time at 1 token/second"""
        client_id = "test_user_6"

        # Exhaust the bucket
        for i in range(5):
            client.post(
                "/api/v1/check",
                json={"client_id": client_id, "tokens": 1}
            )

        # Should be blocked
        response = client.post(
            "/api/v1/check",
            json={"client_id": client_id, "tokens": 1}
        )
        assert response.json() == {"allowed": False}

        # Wait 2 seconds (should refill 2 tokens at 1 token/sec)
        time.sleep(2)

        # Should allow 2 requests
        response = client.post(
            "/api/v1/check",
            json={"client_id": client_id, "tokens": 1}
        )
        assert response.json() == {"allowed": True}, "First request after refill should succeed"

        response = client.post(
            "/api/v1/check",
            json={"client_id": client_id, "tokens": 1}
        )
        assert response.json() == {"allowed": True}, "Second request after refill should succeed"

        # Third should fail (only 2 tokens refilled)
        response = client.post(
            "/api/v1/check",
            json={"client_id": client_id, "tokens": 1}
        )
        assert response.json() == {"allowed": False}, "Third request should be blocked"

    def test_status_endpoint(self):
        """Test the status endpoint shows correct bucket state"""
        client_id = "test_user_7"

        # Check initial status (new bucket)
        response = client.get(f"/api/v1/status/{client_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["capacity"] == 5
        assert data["available_tokens"] == 5
        assert data["refill_rate"] == 1

        # Consume some tokens
        client.post(
            "/api/v1/check",
            json={"client_id": client_id, "tokens": 3}
        )

        # Check status again (should be around 2 tokens, allow for small refill)
        response = client.get(f"/api/v1/status/{client_id}")
        data = response.json()
        assert data["capacity"] == 5
        assert 2.0 <= data["available_tokens"] <= 2.1, \
            f"Expected ~2 tokens, got {data['available_tokens']}"

    def test_invalid_token_amount(self):
        """Test validation of token amounts"""
        client_id = "test_user_8"

        # Test tokens = 0 (should fail validation)
        response = client.post(
            "/api/v1/check",
            json={"client_id": client_id, "tokens": 0}
        )
        assert response.status_code == 422  # Validation error

        # Test tokens > 5 (exceeds capacity, should fail validation)
        response = client.post(
            "/api/v1/check",
            json={"client_id": client_id, "tokens": 6}
        )
        assert response.status_code == 422  # Validation error

    def test_missing_client_id(self):
        """Test that client_id is required"""
        response = client.post(
            "/api/v1/check",
            json={"tokens": 1}
        )
        assert response.status_code == 422  # Validation error

    def test_concurrent_clients(self):
        """Test multiple clients can operate independently"""
        clients = ["concurrent_1", "concurrent_2", "concurrent_3"]

        # Each client makes 3 requests
        for client_id in clients:
            for i in range(3):
                response = client.post(
                    "/api/v1/check",
                    json={"client_id": client_id, "tokens": 1}
                )
                assert response.json() == {"allowed": True}, \
                    f"Client {client_id} request {i+1} should succeed"

        # Each client should still have 2 tokens left
        for client_id in clients:
            response = client.post(
                "/api/v1/check",
                json={"client_id": client_id, "tokens": 2}
            )
            assert response.json() == {"allowed": True}, \
                f"Client {client_id} should have 2 tokens remaining"

    def test_bucket_does_not_exceed_capacity(self):
        """Test that refilling doesn't exceed bucket capacity"""
        client_id = "test_user_9"

        # Use 1 token
        client.post(
            "/api/v1/check",
            json={"client_id": client_id, "tokens": 1}
        )

        # Wait long enough to refill beyond capacity (10 seconds)
        time.sleep(10)

        # Should still only have capacity (5 tokens), not 5 + 10
        response = client.get(f"/api/v1/status/{client_id}")
        data = response.json()
        assert data["available_tokens"] <= 5, "Tokens should not exceed capacity"
        assert data["available_tokens"] == 5, "Bucket should be at full capacity"
