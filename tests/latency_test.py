"""
Simple latency tester for any Flask app / REST API.

Usage examples:
  python latency_test.py http://127.0.0.1:5000/assets
  python latency_test.py http://127.0.0.1:5000/assets -n 1000
  python latency_test.py http://127.0.0.1:5000/inspections -m POST \
      --json '{"asset_id": 1, "temperature": 72.5}' -n 500

Notes:
  - Start your Flask app first (flask run) in another terminal.
  - For POST endpoints that use unique idempotency keys, pass --unique-key
    NAME so each request gets a fresh key (e.g. --unique-key request_key).
"""
import argparse
import json
import statistics
import time
import uuid

import requests


def percentile(sorted_values, p):
    k = int(round((p / 100) * (len(sorted_values) - 1)))
    return sorted_values[k]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("-m", "--method", default="GET")
    parser.add_argument("-n", "--requests", type=int, default=1000)
    parser.add_argument("--json", help="JSON body as a string (for POST/PUT)")
    parser.add_argument("--unique-key", help="JSON field to fill with a fresh UUID each request")
    parser.add_argument("--warmup", type=int, default=20)
    args = parser.parse_args()

    body = json.loads(args.json) if args.json else None
    session = requests.Session()

    def send():
        payload = dict(body) if body else None
        if payload is not None and args.unique_key:
            payload[args.unique_key] = str(uuid.uuid4())
        start = time.perf_counter()
        r = session.request(args.method,args.url,json=payload,timeout=10)
        return (time.perf_counter() - start) * 1000, r.status_code

    for _ in range(args.warmup):
        send()

    times, statuses = [], {}
    wall_start = time.perf_counter()
    for _ in range(args.requests):
        ms, code = send()
        times.append(ms)
        statuses[code] = statuses.get(code, 0) + 1
    wall = time.perf_counter() - wall_start

    times.sort()
    print(f"\nRequests:        {args.requests}")
    print(f"Status codes:    {statuses}")
    print(f"Average:         {statistics.mean(times):.1f} ms")
    print(f"Median (p50):    {percentile(times, 50):.1f} ms")
    print(f"p95:             {percentile(times, 95):.1f} ms")
    print(f"p99:             {percentile(times, 99):.1f} ms")
    print(f"Max:             {times[-1]:.1f} ms")
    print(f"Throughput:      {args.requests / wall:.0f} requests/sec (sequential)")


if __name__ == "__main__":
    main()