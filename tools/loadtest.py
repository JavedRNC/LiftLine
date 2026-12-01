"""Morning-rush load test: many members log in and open their profile at once.

    python tools/loadtest.py --url https://liftline-api.onrender.com --gym demo \
        --users 9990000001 --password '...' --concurrency 50 --requests 300

Reports p50/p95/max latency and status codes. 503s mean the request gate shed load (expected
under overload — tune GATE_MAX_ACTIVE / plan size); 5xx other than 503 or timeouts are bugs.
Run it against the TEST environment, never prod.
"""
import argparse
import asyncio
import statistics
import time
from collections import Counter

import httpx


async def one(client, args, login_id, stats, codes):
    t = time.perf_counter()
    try:
        r = await client.post("/api/auth/login", json={"gym_code": args.gym, "login_id": login_id,
                                                        "password": args.password})
        codes[r.status_code] += 1
        if r.status_code == 200:
            tok = r.json()["access_token"]
            r2 = await client.get("/api/members/me", headers={"Authorization": f"Bearer {tok}"})
            codes[f"me:{r2.status_code}"] += 1
    except httpx.HTTPError as exc:
        codes[type(exc).__name__] += 1
    stats.append(time.perf_counter() - t)


async def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", required=True)
    p.add_argument("--gym", default="demo")
    p.add_argument("--users", required=True, help="comma-separated login ids (cycled)")
    p.add_argument("--password", required=True)
    p.add_argument("--concurrency", type=int, default=50)
    p.add_argument("--requests", type=int, default=300)
    args = p.parse_args()
    users = args.users.split(",")
    stats, codes = [], Counter()
    sem = asyncio.Semaphore(args.concurrency)
    limits = httpx.Limits(max_connections=args.concurrency)
    async with httpx.AsyncClient(base_url=args.url, timeout=60, limits=limits) as client:
        async def run(i):
            async with sem:
                await one(client, args, users[i % len(users)], stats, codes)
        start = time.perf_counter()
        await asyncio.gather(*(run(i) for i in range(args.requests)))
        wall = time.perf_counter() - start
    stats.sort()
    print(f"requests={len(stats)} wall={wall:.1f}s throughput={len(stats) / wall:.1f}/s")
    print(f"p50={statistics.median(stats):.2f}s p95={stats[int(len(stats) * .95) - 1]:.2f}s max={stats[-1]:.2f}s")
    print("codes:", dict(codes))
    print("NOTE: login is rate limited per IP (30/5min); run from several IPs or raise limits on test.")


if __name__ == "__main__":
    asyncio.run(main())
