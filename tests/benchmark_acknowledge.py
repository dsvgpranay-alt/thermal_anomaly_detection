
import requests
import time
import statistics

BASE_URL = "http://127.0.0.1:5000/alerts"
TOTAL_REQUESTS = 1000

times = []
statuses = {}

session = requests.Session()

for alert_id in range(1, TOTAL_REQUESTS + 1):
    url = f"{BASE_URL}/{alert_id}/acknowledge"

    payload = {
        "acknowledged_by": "benchmark_user"
    }

    start = time.perf_counter()

    try:
        response = session.patch(
            url,
            json=payload,
            timeout=10
        )

        elapsed = (time.perf_counter() - start) * 1000
        times.append(elapsed)

        code = response.status_code
        statuses[code] = statuses.get(code, 0) + 1

    except requests.RequestException as error:
        print(f"Request {alert_id} failed: {error}")

if times:
    times.sort()

    def percentile(p):
        index = round((p / 100) * (len(times) - 1))
        return times[index]

    print(f"\nRequests attempted: {TOTAL_REQUESTS}")
    print(f"Successful HTTP 200: {statuses.get(200, 0)}")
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
