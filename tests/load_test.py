"""
Load testing script for rate limiter endpoint.

This script tests the system's ability to handle high request volumes
and demonstrates rate limiting behavior under load.

Usage:
    python tests/load_test.py --clients 10 --requests 100 --duration 10
"""
import asyncio
import aiohttp
import time
import argparse
from typing import Dict, List
from collections import defaultdict


class LoadTester:
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.endpoint = f"{base_url}/api/v1/check"
        self.results = {
            "allowed": 0,
            "rate_limited": 0,
            "errors": 0,
            "total_requests": 0,
            "response_times": []
        }
        self.client_results = defaultdict(lambda: {"allowed": 0, "rate_limited": 0})

    async def send_request(
        self,
        session: aiohttp.ClientSession,
        client_id: str,
        tokens: int = 1
    ) -> Dict:
        """Send a single request and record metrics"""
        start_time = time.time()
        try:
            async with session.post(
                self.endpoint,
                json={"client_id": client_id, "tokens": tokens},
                timeout=aiohttp.ClientTimeout(total=5)
            ) as response:
                data = await response.json()
                response_time = time.time() - start_time

                self.results["total_requests"] += 1
                self.results["response_times"].append(response_time)

                if data.get("allowed"):
                    self.results["allowed"] += 1
                    self.client_results[client_id]["allowed"] += 1
                else:
                    self.results["rate_limited"] += 1
                    self.client_results[client_id]["rate_limited"] += 1

                return {"status": "success", "allowed": data.get("allowed"), "time": response_time}
        except Exception as e:
            self.results["errors"] += 1
            self.results["total_requests"] += 1
            return {"status": "error", "error": str(e)}

    async def single_client_burst(
        self,
        session: aiohttp.ClientSession,
        client_id: str,
        num_requests: int
    ):
        """Send a burst of requests from a single client"""
        tasks = [
            self.send_request(session, client_id)
            for _ in range(num_requests)
        ]
        return await asyncio.gather(*tasks)

    async def continuous_load(
        self,
        num_clients: int,
        requests_per_client: int,
        stagger_ms: int = 0
    ):
        """
        Generate continuous load with multiple clients.

        Args:
            num_clients: Number of concurrent clients
            requests_per_client: Requests per client
            stagger_ms: Milliseconds to stagger client starts (helps reach exact RPS)
        """
        async with aiohttp.ClientSession() as session:
            client_ids = [f"load_test_client_{i}" for i in range(num_clients)]

            tasks = []
            for i, client_id in enumerate(client_ids):
                if stagger_ms > 0:
                    await asyncio.sleep(stagger_ms / 1000)
                tasks.append(self.single_client_burst(session, client_id, requests_per_client))

            await asyncio.gather(*tasks)

    async def sustained_load(self, target_rps: int, duration_seconds: int):
        """
        Generate sustained load at target requests per second.

        Args:
            target_rps: Target requests per second
            duration_seconds: Duration to maintain load
        """
        async with aiohttp.ClientSession() as session:
            end_time = time.time() + duration_seconds
            request_interval = 1.0 / target_rps
            request_count = 0

            while time.time() < end_time:
                client_id = f"sustained_client_{request_count % 100}"  # Rotate through 100 clients
                asyncio.create_task(self.send_request(session, client_id))
                request_count += 1
                await asyncio.sleep(request_interval)

    def print_summary(self, duration: float):
        """Print test results summary"""
        print("\n" + "="*60)
        print("LOAD TEST RESULTS")
        print("="*60)

        print(f"\nTest Duration: {duration:.2f} seconds")
        print(f"Total Requests: {self.results['total_requests']}")
        print(f"Requests/Second: {self.results['total_requests'] / duration:.2f}")

        print(f"\nResults:")
        print(f"  ✓ Allowed: {self.results['allowed']} ({self.results['allowed']/self.results['total_requests']*100:.1f}%)")
        print(f"  ✗ Rate Limited: {self.results['rate_limited']} ({self.results['rate_limited']/self.results['total_requests']*100:.1f}%)")
        print(f"  ⚠ Errors: {self.results['errors']}")

        if self.results["response_times"]:
            times = sorted(self.results["response_times"])
            print(f"\nResponse Times:")
            print(f"  Min: {min(times)*1000:.2f}ms")
            print(f"  Max: {max(times)*1000:.2f}ms")
            print(f"  Avg: {sum(times)/len(times)*1000:.2f}ms")
            print(f"  p50: {times[len(times)//2]*1000:.2f}ms")
            print(f"  p95: {times[int(len(times)*0.95)]*1000:.2f}ms")
            print(f"  p99: {times[int(len(times)*0.99)]*1000:.2f}ms")

        print(f"\nPer-Client Breakdown (top 10):")
        sorted_clients = sorted(
            self.client_results.items(),
            key=lambda x: x[1]["allowed"] + x[1]["rate_limited"],
            reverse=True
        )[:10]

        for client_id, stats in sorted_clients:
            total = stats["allowed"] + stats["rate_limited"]
            print(f"  {client_id}: {stats['allowed']} allowed, {stats['rate_limited']} limited (total: {total})")

        print("\n" + "="*60)


async def run_burst_test(clients: int, requests_per_client: int):
    """Run a burst test: many clients sending many requests simultaneously"""
    print(f"\n🚀 BURST TEST: {clients} clients × {requests_per_client} requests")
    print(f"   Expected total: {clients * requests_per_client} requests")

    tester = LoadTester()
    start = time.time()
    await tester.continuous_load(clients, requests_per_client)
    duration = time.time() - start

    tester.print_summary(duration)


async def run_sustained_test(target_rps: int, duration: int):
    """Run a sustained load test at target RPS"""
    print(f"\n⏱️  SUSTAINED TEST: {target_rps} req/s for {duration} seconds")
    print(f"   Expected total: ~{target_rps * duration} requests")

    tester = LoadTester()
    start = time.time()
    await tester.sustained_load(target_rps, duration)
    actual_duration = time.time() - start

    tester.print_summary(actual_duration)


async def run_rate_limit_validation():
    """Validate that rate limiting works correctly"""
    print("\n✅ RATE LIMIT VALIDATION TEST")
    print("   Testing: Single client exhausts bucket, then gets rate limited")

    tester = LoadTester()

    async with aiohttp.ClientSession() as session:
        client_id = "validation_client"

        # Send 10 requests (bucket capacity is 5)
        print("\n   Sending 10 requests from single client...")
        for i in range(10):
            result = await tester.send_request(session, client_id)
            status = "✓" if result.get("allowed") else "✗"
            print(f"   Request {i+1}: {status}")

    print(f"\n   Results: {tester.results['allowed']} allowed, {tester.results['rate_limited']} rate limited")

    expected_allowed = 5
    expected_limited = 5

    if tester.results["allowed"] == expected_allowed and tester.results["rate_limited"] == expected_limited:
        print("   ✅ Rate limiting working correctly!")
    else:
        print(f"   ⚠️  Unexpected results (expected {expected_allowed} allowed, {expected_limited} limited)")


def main():
    parser = argparse.ArgumentParser(description="Load test the rate limiter")
    parser.add_argument("--test", choices=["burst", "sustained", "validate", "all"],
                       default="all", help="Test type to run")
    parser.add_argument("--clients", type=int, default=100,
                       help="Number of concurrent clients (burst test)")
    parser.add_argument("--requests", type=int, default=10,
                       help="Requests per client (burst test)")
    parser.add_argument("--rps", type=int, default=1000,
                       help="Target requests per second (sustained test)")
    parser.add_argument("--duration", type=int, default=10,
                       help="Test duration in seconds (sustained test)")

    args = parser.parse_args()

    print("="*60)
    print("RATE LIMITER LOAD TEST")
    print("="*60)
    print(f"Target: http://localhost:8000/api/v1/check")
    print(f"Rate limit: 5 tokens/client, 1 token/sec refill")

    if args.test == "validate" or args.test == "all":
        asyncio.run(run_rate_limit_validation())

    if args.test == "burst" or args.test == "all":
        asyncio.run(run_burst_test(args.clients, args.requests))

    if args.test == "sustained" or args.test == "all":
        asyncio.run(run_sustained_test(args.rps, args.duration))


if __name__ == "__main__":
    main()
