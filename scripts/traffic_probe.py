import sys
import time
import urllib.error
import urllib.request


def probe(url: str, tenant_id: str = "st-pauls-osogbo", iterations: int = 60, delay: float = 0.5):
    successes = 0
    failures = 0
    rev_counts: dict[str, int] = {}

    for i in range(1, iterations + 1):
        req = urllib.request.Request(
            f"{url.rstrip('/')}/api/v1/records",
            headers={"X-Tenant-ID": tenant_id, "X-Actor-Role": "staff"},
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                rev = resp.headers.get("X-App-Revision", "unknown")
                ms = resp.headers.get("X-Response-Time-Ms", "?")
                successes += 1
                rev_counts[rev] = rev_counts.get(rev, 0) + 1
                print(f"[{i:02d}] HTTP {resp.status} | rev={rev} | {ms}ms | counts={rev_counts}")
        except urllib.error.URLError as exc:
            failures += 1
            print(f"[{i:02d}] FAILED ({exc}) | successes={successes} failures={failures}")
        time.sleep(delay)

    print(f"\nSummary -> Successes: {successes}, Failures: {failures}, Revisions: {rev_counts}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scripts/traffic_probe.py <CLOUD_RUN_URL>")
        sys.exit(1)
    probe(sys.argv[1])