
import requests
import time
import statistics
import uuid
from datetime import datetime, timezone

URL = "http://127.0.0.1:5000/inspections"
TOTAL_REQUESTS = 1000

ASSET_ID = "BLR-01"

times = []
statuses = {}

session = requests.Session()

for i in range(TOTAL_REQUESTS):
    payload = {
        "asset_id": ASSET_ID,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "max_temp_C": 85,
        "mean_temp_C": 75,
        "idempotency_key": str(uuid.uuid4())
    }

    start = time.perf_counter()

    try:
        response = session.post(
            URL,
            json=payload,
            timeout=10
        )

        elapsed = (time.perf_counter() - start) * 1000
        times.append(elapsed)

        code = response.status_code
        statuses[code] = statuses.get(code, 0) + 1

    except requests.RequestException as error:
        print(f"Request {i + 1} failed: {error}")

if times:
    times.sort()

    def percentile(p):
        index = round((p / 100) * (len(times) - 1))
        return times[index]

    print(f"\nRequests attempted: {TOTAL_REQUESTS}")
    print(f"Successful HTTP 201: {statuses.get(201, 0)}")
    print(f"Status codes: {statuses}")
    print(f"Average: {statistics.mean(times):.2f} ms")
    print(f"Median (p50): {percentile(50):.2f} ms")
    print(f"p95: {percentile(95):.2f} ms")
    print(f"p99: {percentile(99):.2f} ms")
    print(f"Maximum: {times[-1]:.2f} ms")
    print(
        f"Throughput: "
        f"{len(times) / (sum(times) / 1000):.2f} req/s (approx.)"
    )
