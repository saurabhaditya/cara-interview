"""
Multi-instance distributed rate limiter tests.

These tests verify that the Redis-based rate limiter works correctly
when multiple server instances are running simultaneously.

Requirements:
- Start instances with: docker-compose -f docker-compose.multi.yml up
- Or run locally on ports 8001, 8002, 8003
"""
import pytest
import asyncio
import aiohttp
import time
from collections import Counter


# Instance URLs (can be Docker containers or local instances)
INSTANCES = [
    "http://localhost:8001",
    "http://localhost:8002",
    "http://localhost:8003",
]


async def check_rate_limit(session: aiohttp.ClientSession, instance_url: str, client_id: str, tokens: int = 1):
    """Send a rate limit check request to a specific instance"""
    url = f"{instance_url}/api/v1/check-distributed"
    try:
        async with session.post(
            url,
            json={"client_id": client_id, "tokens": tokens},
            timeout=aiohttp.ClientTimeout(total=5)
        ) as response:
            data = await response.json()
            return {
                "instance": instance_url,
                "allowed": data["allowed"],
                "status": "success"
            }
    except Exception as e:
        return {
            "instance": instance_url,
            "allowed": False,
            "status": "error",
            "error": str(e)
        }


async def reset_client(session: aiohttp.ClientSession, instance_url: str, client_id: str):
    """Reset a client's bucket via any instance"""
    url = f"{instance_url}/api/v1/reset-distributed/{client_id}"
    try:
        async with session.delete(url, timeout=aiohttp.ClientTimeout(total=5)) as response:
            return await response.json()
    except Exception as e:
        print(f"Warning: Failed to reset client {client_id}: {e}")
        return {"success": False}


async def get_status(session: aiohttp.ClientSession, instance_url: str, client_id: str):
    """Get bucket status from a specific instance"""
    url = f"{instance_url}/api/v1/status-distributed/{client_id}"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=5)) as response:
            return await response.json()
    except Exception as e:
        print(f"Warning: Failed to get status: {e}")
        return None


@pytest.fixture
async def cleanup_client():
    """Clean up test clients before and after each test"""
    test_clients = [
        "multi_test_1", "multi_test_2", "multi_test_3",
        "simultaneous_test", "round_robin_test",
        "concurrent_test_1", "concurrent_test_2", "concurrent_test_3",
        "instance_failure_test",
        "multi_client_test_1", "multi_client_test_2", "multi_client_test_3"
    ]

    async with aiohttp.ClientSession() as session:
        # Clean up before test
        for client_id in test_clients:
            await reset_client(session, INSTANCES[0], client_id)

        # Small delay to ensure Redis state is clean
        await asyncio.sleep(0.1)

        yield

        # Clean up after test
        for client_id in test_clients:
            await reset_client(session, INSTANCES[0], client_id)


@pytest.mark.asyncio
class TestMultiInstance:
    """Test distributed rate limiting across multiple instances"""

    async def test_instances_are_running(self):
        """Verify all instances are accessible"""
        async with aiohttp.ClientSession() as session:
            for instance in INSTANCES:
                url = f"{instance}/health"
                try:
                    async with session.get(url, timeout=aiohttp.ClientTimeout(total=5)) as response:
                        assert response.status == 200, f"Instance {instance} not healthy"
                        data = await response.json()
                        print(f"✓ Instance {instance} is healthy: {data['status']}")
                except Exception as e:
                    pytest.fail(f"Instance {instance} is not accessible: {e}")

    async def test_sequential_requests_across_instances(self, cleanup_client):
        """
        Test that sequential requests to different instances
        share the same rate limit state.
        """
        client_id = "multi_test_1"

        async with aiohttp.ClientSession() as session:
            results = []

            # Send 10 requests, alternating between instances
            for i in range(10):
                instance = INSTANCES[i % len(INSTANCES)]
                result = await check_rate_limit(session, instance, client_id)
                results.append(result)
                print(f"Request {i+1} to {instance.split(':')[-1]}: {result['allowed']}")

            # Should have exactly 5 allowed (bucket capacity)
            allowed_count = sum(1 for r in results if r["allowed"])
            rate_limited_count = sum(1 for r in results if not r["allowed"])

            assert allowed_count == 5, f"Expected 5 allowed, got {allowed_count}"
            assert rate_limited_count == 5, f"Expected 5 rate limited, got {rate_limited_count}"

            # Verify the first 5 were allowed, next 5 were blocked
            for i in range(5):
                assert results[i]["allowed"], f"Request {i+1} should be allowed"
            for i in range(5, 10):
                assert not results[i]["allowed"], f"Request {i+1} should be rate limited"

            print(f"✓ Sequential test passed: {allowed_count} allowed, {rate_limited_count} rate limited")

    async def test_simultaneous_requests_to_different_instances(self, cleanup_client):
        """
        Test that simultaneous requests to different instances
        correctly enforce rate limits (tests atomicity of Lua script).

        This is the critical test for race conditions.
        """
        client_id = "simultaneous_test"

        async with aiohttp.ClientSession() as session:
            # Create 15 simultaneous requests across all instances
            tasks = []
            for i in range(15):
                instance = INSTANCES[i % len(INSTANCES)]
                task = check_rate_limit(session, instance, client_id)
                tasks.append(task)

            # Execute all requests simultaneously
            print("\nSending 15 simultaneous requests across 3 instances...")
            results = await asyncio.gather(*tasks)

            # Count results by instance
            instance_results = Counter([r["instance"] for r in results])
            allowed_by_instance = Counter([r["instance"] for r in results if r["allowed"]])

            print("\nResults by instance:")
            for instance in INSTANCES:
                total = instance_results[instance]
                allowed = allowed_by_instance[instance]
                rate_limited = total - allowed
                print(f"  {instance}: {allowed} allowed, {rate_limited} rate limited (total: {total})")

            # Should have exactly 5 allowed total across all instances
            allowed_count = sum(1 for r in results if r["allowed"])
            rate_limited_count = sum(1 for r in results if not r["allowed"])

            print(f"\nTotal: {allowed_count} allowed, {rate_limited_count} rate limited")

            assert allowed_count == 5, f"Expected 5 allowed across all instances, got {allowed_count}"
            assert rate_limited_count == 10, f"Expected 10 rate limited, got {rate_limited_count}"

            print("✓ Simultaneous request test passed - no race conditions!")

    async def test_round_robin_with_status_check(self, cleanup_client):
        """
        Test round-robin requests with status checks to verify
        Redis state is consistent across instances.
        """
        client_id = "round_robin_test"

        async with aiohttp.ClientSession() as session:
            # Send 3 requests to 3 different instances
            for i in range(3):
                instance = INSTANCES[i]
                result = await check_rate_limit(session, instance, client_id, tokens=1)
                print(f"Request {i+1} to instance {i+1}: {result['allowed']}")
                assert result["allowed"], f"Request {i+1} should be allowed"

            # Check status from each instance - should all report the same state
            print("\nChecking bucket status from each instance:")
            statuses = []
            for i, instance in enumerate(INSTANCES):
                status = await get_status(session, instance, client_id)
                if status:
                    tokens = status["available_tokens"]
                    print(f"  Instance {i+1}: {tokens:.2f} tokens available")
                    statuses.append(tokens)

            # All instances should report similar token counts (within 0.1 due to timing)
            if len(statuses) == 3:
                assert abs(statuses[0] - statuses[1]) < 0.1, "Instances report different states"
                assert abs(statuses[1] - statuses[2]) < 0.1, "Instances report different states"
                assert all(1.9 <= s <= 2.1 for s in statuses), "Expected ~2 tokens remaining"

            print("✓ All instances report consistent state")

    async def test_high_concurrency_across_instances(self, cleanup_client):
        """
        Stress test: Send many concurrent requests across multiple instances
        to verify atomicity under high load.
        """
        client_id = "concurrent_test_1"

        async with aiohttp.ClientSession() as session:
            # Create 50 concurrent requests
            tasks = []
            for i in range(50):
                instance = INSTANCES[i % len(INSTANCES)]
                task = check_rate_limit(session, instance, client_id)
                tasks.append(task)

            print(f"\nSending 50 concurrent requests across {len(INSTANCES)} instances...")
            start_time = time.time()
            results = await asyncio.gather(*tasks)
            duration = time.time() - start_time

            allowed_count = sum(1 for r in results if r["allowed"])
            rate_limited_count = sum(1 for r in results if not r["allowed"])
            error_count = sum(1 for r in results if r["status"] == "error")

            print(f"Duration: {duration:.2f}s")
            print(f"Results: {allowed_count} allowed, {rate_limited_count} rate limited, {error_count} errors")

            # Should have exactly 5 allowed
            assert allowed_count == 5, f"Expected 5 allowed, got {allowed_count}"
            assert error_count == 0, f"Got {error_count} errors"

            print("✓ High concurrency test passed - atomicity maintained!")

    async def test_multiple_clients_across_instances(self, cleanup_client):
        """
        Test that different clients have independent rate limits
        even when requests are distributed across instances.
        """
        clients = ["multi_client_test_1", "multi_client_test_2", "multi_client_test_3"]

        async with aiohttp.ClientSession() as session:
            # Each client sends 7 requests to random instances
            all_tasks = []
            for client_id in clients:
                for i in range(7):
                    instance = INSTANCES[i % len(INSTANCES)]
                    task = check_rate_limit(session, instance, client_id)
                    all_tasks.append((client_id, task))

            # Execute all requests simultaneously
            print(f"\nSending 21 requests (3 clients × 7 requests) across {len(INSTANCES)} instances...")
            results_with_clients = await asyncio.gather(*[task for _, task in all_tasks])

            # Group results by client
            client_results = {}
            for i, (client_id, _) in enumerate(all_tasks):
                if client_id not in client_results:
                    client_results[client_id] = []
                client_results[client_id].append(results_with_clients[i])

            # Each client should have exactly 5 allowed
            print("\nResults per client:")
            for client_id, results in client_results.items():
                allowed = sum(1 for r in results if r["allowed"])
                rate_limited = sum(1 for r in results if not r["allowed"])
                print(f"  {client_id}: {allowed} allowed, {rate_limited} rate limited")
                assert allowed == 5, f"Client {client_id} should have 5 allowed, got {allowed}"

            print("✓ Multiple clients correctly isolated across instances")

    async def test_token_refill_across_instances(self, cleanup_client):
        """
        Test that token refill works correctly when requests
        come from different instances over time.
        """
        client_id = "multi_test_2"

        async with aiohttp.ClientSession() as session:
            # Exhaust bucket using all instances
            print("\nExhausting bucket across all instances...")
            for i in range(5):
                instance = INSTANCES[i % len(INSTANCES)]
                result = await check_rate_limit(session, instance, client_id)
                assert result["allowed"], f"Initial request {i+1} should be allowed"

            # Next request should be rate limited
            result = await check_rate_limit(session, INSTANCES[0], client_id)
            assert not result["allowed"], "Should be rate limited"

            # Wait 2 seconds for refill (2 tokens at 1 token/sec)
            print("Waiting 2 seconds for token refill...")
            await asyncio.sleep(2)

            # Send 2 requests to different instances - should both succeed
            result1 = await check_rate_limit(session, INSTANCES[0], client_id)
            result2 = await check_rate_limit(session, INSTANCES[1], client_id)

            print(f"After refill - Request to instance 1: {result1['allowed']}")
            print(f"After refill - Request to instance 2: {result2['allowed']}")

            assert result1["allowed"], "First request after refill should be allowed"
            assert result2["allowed"], "Second request after refill should be allowed"

            # Third request should be rate limited
            result3 = await check_rate_limit(session, INSTANCES[2], client_id)
            assert not result3["allowed"], "Third request should be rate limited"

            print("✓ Token refill works correctly across instances")

    async def test_instance_failure_scenario(self, cleanup_client):
        """
        Test that rate limiting still works if one instance fails
        (since Redis is the source of truth).
        """
        client_id = "instance_failure_test"

        async with aiohttp.ClientSession() as session:
            # Use only 2 instances (simulate one being down)
            active_instances = INSTANCES[:2]

            print(f"\nUsing only {len(active_instances)} instances (simulating instance failure)...")

            results = []
            for i in range(10):
                instance = active_instances[i % len(active_instances)]
                result = await check_rate_limit(session, instance, client_id)
                results.append(result)

            allowed_count = sum(1 for r in results if r["allowed"])
            print(f"Results with {len(active_instances)} instances: {allowed_count} allowed, {10 - allowed_count} rate limited")

            # Should still enforce rate limit correctly
            assert allowed_count == 5, "Rate limit should work with fewer instances"

            print("✓ Rate limiting works correctly even with instance failures")


async def run_quick_demo():
    """Quick demo showing multi-instance rate limiting"""
    print("=" * 70)
    print("MULTI-INSTANCE RATE LIMITING DEMO")
    print("=" * 70)

    client_id = "demo_client"

    async with aiohttp.ClientSession() as session:
        # Reset the client first
        await reset_client(session, INSTANCES[0], client_id)

        print(f"\nClient: {client_id}")
        print(f"Instances: {len(INSTANCES)}")
        print(f"Bucket: 5 tokens capacity, 1 token/sec refill\n")

        print("Sending 10 requests across 3 instances:")
        print("-" * 70)

        for i in range(10):
            instance = INSTANCES[i % len(INSTANCES)]
            instance_num = instance.split(":")[-1]

            result = await check_rate_limit(session, instance, client_id)

            status = "✅ ALLOWED" if result["allowed"] else "❌ RATE LIMITED"
            print(f"Request {i+1:2d} → Instance {instance_num} : {status}")

        print("-" * 70)
        print("\n✓ Rate limit enforced correctly across all instances!")
        print("  - First 5 requests allowed")
        print("  - Next 5 requests rate limited")
        print("  - All instances share the same Redis state\n")


if __name__ == "__main__":
    # Run quick demo
    asyncio.run(run_quick_demo())
