"""Pure-ASGI request gate (bulkhead).

FastAPI runs sync endpoints on a threadpool while each request holds a DB connection. If more
requests run concurrently than the pool can serve, threads wait on connections held by requests
waiting on threads -> deadlock until pool_timeout. The gate caps concurrently *running* requests;
waiters hold nothing (no thread, no connection). Excess load gets a fast 503 instead.

Install it as the INNERMOST middleware (add it first).
"""
import asyncio
import json


class RequestGate:
    def __init__(self, app, max_active: int = 8, wait_seconds: float = 5.0,
                 max_waiting: int = 64, bypass_paths: tuple[str, ...] = ("/", "/health")):
        self.app = app
        self.max_active = max_active
        self.wait_seconds = wait_seconds
        self.max_waiting = max_waiting
        self.bypass_paths = bypass_paths
        self._sem: asyncio.Semaphore | None = None
        self._waiting = 0

    def _semaphore(self) -> asyncio.Semaphore:
        if self._sem is None:
            self._sem = asyncio.Semaphore(self.max_active)
        return self._sem

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope.get("method") == "OPTIONS"
            or scope.get("path") in self.bypass_paths
        ):
            await self.app(scope, receive, send)
            return

        sem = self._semaphore()
        if self._waiting >= self.max_waiting:
            await self._busy(send)
            return

        self._waiting += 1
        try:
            await asyncio.wait_for(sem.acquire(), timeout=self.wait_seconds)
        except (asyncio.TimeoutError, TimeoutError):
            await self._busy(send)
            return
        finally:
            self._waiting -= 1

        try:
            await self.app(scope, receive, send)
        finally:
            sem.release()

    @staticmethod
    async def _busy(send):
        body = json.dumps({"detail": "Server busy, please retry"}).encode()
        await send({
            "type": "http.response.start",
            "status": 503,
            "headers": [
                (b"content-type", b"application/json"),
                (b"retry-after", b"2"),
                (b"content-length", str(len(body)).encode()),
            ],
        })
        await send({"type": "http.response.body", "body": body})
