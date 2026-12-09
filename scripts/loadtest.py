"""Simple API load smoke test.

Usage:
  python scripts/loadtest.py --base-url http://127.0.0.1:8000 --requests 100 --concurrency 10
"""

import argparse
import asyncio
import statistics
import time

import httpx


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--username", default="demo")
    parser.add_argument("--password", default="demo1234")
    args = parser.parse_args()

    async with httpx.AsyncClient(base_url=args.base_url, timeout=20) as client:
        login = await client.post(
            "/api/auth/login",
            json={"username": args.username, "password": args.password},
        )
        login.raise_for_status()
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        semaphore = asyncio.Semaphore(args.concurrency)
        latencies: list[float] = []
        errors = 0

        async def one() -> None:
            nonlocal errors
            async with semaphore:
                started = time.perf_counter()
                try:
                    response = await client.get("/api/dashboard", headers=headers)
                    if response.status_code >= 400:
                        errors += 1
                except httpx.HTTPError:
                    errors += 1
                finally:
                    latencies.append((time.perf_counter() - started) * 1000)

        await asyncio.gather(*(one() for _ in range(args.requests)))

    latencies.sort()
    p95_index = max(0, int(len(latencies) * 0.95) - 1)
    print(
        {
            "requests": len(latencies),
            "errors": errors,
            "error_rate": round(errors / max(len(latencies), 1), 4),
            "p50_ms": round(statistics.median(latencies), 2),
            "p95_ms": round(latencies[p95_index], 2),
            "max_ms": round(max(latencies), 2),
        }
    )


if __name__ == "__main__":
    asyncio.run(main())
