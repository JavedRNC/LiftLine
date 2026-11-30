"""Request gate: excess concurrent requests get a fast 503 instead of deadlocking the pool."""
import asyncio

import httpx

from app.gate import RequestGate


async def slow_app(scope, receive, send):
    await asyncio.sleep(0.3)
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"ok"})


def test_gate_sheds_load_and_recovers():
    async def run():
        gate = RequestGate(slow_app, max_active=2, wait_seconds=0.05, max_waiting=10)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=gate),
                                     base_url="http://t") as c:
            rs = await asyncio.gather(*[c.get("/api/x") for _ in range(6)])
            codes = sorted(r.status_code for r in rs)
            assert codes.count(200) == 2 and codes.count(503) == 4
            assert all(r.headers.get("retry-after") for r in rs if r.status_code == 503)
            # after load stops, it serves normally again (no stuck state)
            assert (await c.get("/api/x")).status_code == 200
            # health and OPTIONS bypass the gate
            rs = await asyncio.gather(*[c.get("/") for _ in range(5)])
            assert all(r.status_code == 200 for r in rs)

    asyncio.run(run())
