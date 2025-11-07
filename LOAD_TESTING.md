# Load Testing Guide

## Overview

The rate limiter has been tested to handle **6,000+ requests per second** with proper rate limiting behavior per client.

## Quick Start

```bash
# Activate virtual environment
source venv/bin/activate

# Run all tests
python tests/load_test.py --test all

# Run specific test types
python tests/load_test.py --test validate
python tests/load_test.py --test burst --clients 100 --requests 10
python tests/load_test.py --test sustained --rps 1000 --duration 10
```

## Test Results Summary

### Validation Test
- ✅ Rate limiting works correctly
- Each client gets exactly 5 requests before being rate limited
- Refill rate of 1 token/second verified

### Burst Test Results

**Test: 100 clients × 10 requests = 1,000 total**
- **Throughput**: 5,456 requests/second
- **Duration**: 0.18 seconds
- **Success Rate**: 50% allowed, 50% rate limited (expected)
- **Latency**:
  - p50: 107.90ms
  - p95: 155.56ms
  - p99: 177.81ms

**Test: 200 clients × 20 requests = 4,000 total**
- **Throughput**: 6,470 requests/second
- **Duration**: 0.62 seconds
- **Success Rate**: 25% allowed, 75% rate limited (expected)
- **Latency**:
  - p50: 328.53ms
  - p95: 514.97ms
  - p99: 532.39ms

### Sustained Load Test

**Test: 1,000 RPS for 5 seconds**
- **Actual Throughput**: 909 requests/second
- **Total Requests**: 4,547
- **Success Rate**: 19.8% allowed, 80.2% rate limited
- **Latency**:
  - p50: 0.61ms
  - p95: 1.45ms
  - p99: 2.44ms

## Understanding the Results

### Why are so many requests rate limited?

This is **expected behavior** and demonstrates the rate limiter is working correctly:

1. **Bucket Capacity**: Each client has 5 tokens
2. **Refill Rate**: 1 token per second
3. **Burst Behavior**: Clients can make 5 requests immediately, then must wait for refills

### Example Calculation

For a client making 20 requests in a burst:
- First 5 requests: ✅ Allowed (use initial bucket tokens)
- Next 15 requests: ❌ Rate limited (bucket exhausted, refill too slow)
- Success rate: 5/20 = 25%

## Load Testing Options

### Command Line Arguments

```bash
python tests/load_test.py [options]

Options:
  --test {burst|sustained|validate|all}  Test type to run
  --clients N                             Number of concurrent clients (burst)
  --requests N                            Requests per client (burst)
  --rps N                                 Target requests per second (sustained)
  --duration N                            Test duration in seconds (sustained)
```

### Example Commands

```bash
# Validation test (basic functionality)
python tests/load_test.py --test validate

# Small burst: 50 clients × 5 requests
python tests/load_test.py --test burst --clients 50 --requests 5

# Large burst: 500 clients × 10 requests
python tests/load_test.py --test burst --clients 500 --requests 10

# Sustained load: 2000 RPS for 30 seconds
python tests/load_test.py --test sustained --rps 2000 --duration 30

# Run all test types
python tests/load_test.py --test all
```

## Using Alternative Load Testing Tools

### Apache Bench (ab)

```bash
# Install (if needed)
# macOS: already installed
# Ubuntu: sudo apt-get install apache2-utils

# Run test: 10,000 requests, 100 concurrent
ab -n 10000 -c 100 -p request.json -T application/json \
  http://localhost:8000/api/v1/check

# request.json content:
# {"client_id": "ab_test", "tokens": 1}
```

### wrk (HTTP benchmarking tool)

```bash
# Install
# macOS: brew install wrk
# Ubuntu: sudo apt-get install wrk

# Run test: 10 seconds, 100 connections
wrk -t10 -c100 -d10s \
  -s wrk_script.lua \
  http://localhost:8000/api/v1/check

# wrk_script.lua:
# wrk.method = "POST"
# wrk.body   = '{"client_id": "wrk_test", "tokens": 1}'
# wrk.headers["Content-Type"] = "application/json"
```

### Locust (Python-based load testing)

```bash
# Install
pip install locust

# Create locustfile.py (see example below)

# Run web UI
locust -f locustfile.py

# Or run headless
locust -f locustfile.py --headless -u 1000 -r 100 --run-time 30s
```

**Example locustfile.py:**

```python
from locust import HttpUser, task, between

class RateLimiterUser(HttpUser):
    wait_time = between(0.1, 0.5)

    @task
    def check_rate_limit(self):
        self.client.post(
            "/api/v1/check",
            json={"client_id": f"locust_user_{self.user_id}", "tokens": 1}
        )
```

## Performance Tuning

### If you need higher throughput:

1. **Run with Gunicorn (multiple workers)**:
   ```bash
   gunicorn app.main:app \
     --workers 4 \
     --worker-class uvicorn.workers.UvicornWorker \
     --bind 0.0.0.0:8000
   ```

2. **Adjust uvicorn settings**:
   ```bash
   uvicorn app.main:app \
     --host 0.0.0.0 \
     --port 8000 \
     --workers 4 \
     --loop uvloop
   ```

3. **Use Redis for distributed rate limiting** (if scaling across multiple servers)

## Monitoring During Load Tests

### Check System Resources

```bash
# Monitor CPU and memory
top -pid $(pgrep -f uvicorn)

# Watch response times in real-time
while true; do
  curl -X POST http://localhost:8000/api/v1/check \
    -H "Content-Type: application/json" \
    -d '{"client_id": "monitor", "tokens": 1}' \
    -w "\nTime: %{time_total}s\n" -s
  sleep 0.1
done
```

### Check Application Logs

```bash
# Docker logs
docker compose logs -f app

# Or if running locally
# Check console output
```

## Interpreting Results

### Good Signs ✅
- No errors (connection refused, timeouts)
- Consistent response times under load
- Rate limiting working as expected (some requests allowed, some blocked)
- Per-client isolation (one client's rate limit doesn't affect others)

### Warning Signs ⚠️
- High error rates
- Response times increasing dramatically over time
- Memory leaks (increasing memory usage)
- All requests allowed (rate limiting not working)

## Troubleshooting

### Issue: All requests are rate limited

**Cause**: Bucket capacity too low or refill rate too slow for your use case

**Solution**: Adjust capacity and refill rate in `app/api/rate_limit.py`:
```python
rate_limiter = RateLimiter(capacity=10, refill_rate=2)  # 10 tokens, 2/sec
```

### Issue: Tests timeout or connection errors

**Cause**: Server overloaded or not running

**Solution**:
- Reduce concurrent load
- Increase server workers
- Check server is running: `curl http://localhost:8000/health`

### Issue: High latency (>1 second)

**Cause**: CPU saturation, memory pressure, or synchronous blocking operations

**Solution**:
- Profile the application
- Check for database query performance
- Consider caching strategies
- Use asynchronous operations

## Next Steps

For production deployment:
- Use Redis-based distributed rate limiter
- Implement rate limit headers (X-RateLimit-*)
- Add metrics/monitoring (Prometheus, Grafana)
- Configure alerting for rate limit breaches
- Consider adaptive rate limiting based on system load
