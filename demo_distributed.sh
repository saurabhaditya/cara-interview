#!/bin/bash

echo "=== Testing Distributed Rate Limiter with Redis ==="
echo ""
echo "Client: demo_distributed (5 token capacity, 1 token/sec refill)"
echo ""
echo "Sending 8 requests:"

for i in {1..8}; do
  result=$(curl -s -X POST http://localhost:8000/api/v1/check-distributed \
    -H 'Content-Type: application/json' \
    -d '{"client_id": "demo_distributed", "tokens": 1}')

  allowed=$(echo $result | python3 -c "import sys, json; print(json.load(sys.stdin)['allowed'])")

  if [ "$allowed" = "True" ]; then
    echo "  Request $i: ✅ ALLOWED"
  else
    echo "  Request $i: ❌ RATE LIMITED"
  fi
done

echo ""
echo "Checking Redis state:"
curl -s http://localhost:8000/api/v1/status-distributed/demo_distributed | python3 -m json.tool
