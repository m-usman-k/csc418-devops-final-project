#!/bin/bash
set -euo pipefail

HOST_URL="${1:-http://localhost:30080}"
OUT_DIR="${2:-./results}"
mkdir -p "$OUT_DIR"

echo "=== Normal Load (10 users, 60s) ==="
locust -f locustfile.py --headless -u 10 -r 2 -t 60s --host "$HOST_URL" --csv "$OUT_DIR/normal_load" --only-summary

echo "=== High Load (50 users, 120s) ==="
locust -f locustfile.py --headless -u 50 -r 10 -t 120s --host "$HOST_URL" --csv "$OUT_DIR/high_load" --only-summary
