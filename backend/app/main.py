"""App factory. Middleware order: CORS (outer) -> RequestGate (innermost) -> routes."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import db as dbmod
from .config import Settings, get_settings
from .gate import RequestGate
from .migrate import migrate
from .routers import admin, auth, billing, classes, engage, gym, ops, programs, public
from .seed import seed_platform

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def create_app(settings: Settings | None = None) -> FastAPI:
    s = settings or get_settings()
    s.validate_runtime()
    dbmod.init_engine(s.database_url, s.db_pool_size, s.db_max_overflow)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        migrate(dbmod.engine)
        with dbmod.SessionLocal() as session:
            seed_platform(session, s)
        yield

    app = FastAPI(title="LiftLine API", version="0.1.0", lifespan=lifespan,
                  docs_url=None if s.is_prod else "/docs",
                  redoc_url=None, openapi_url=None if s.is_prod else "/openapi.json")

    # add_middleware prepends, so the FIRST added is the INNERMOST.
    app.add_middleware(RequestGate, max_active=s.gate_max_active,
                       wait_seconds=s.gate_wait_seconds, max_waiting=s.gate_max_waiting)
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_list, allow_credentials=False,
                       expose_headers=["Content-Disposition", "X-Imported-Count"],
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                       allow_headers=["Authorization", "Content-Type"])

    @app.get("/", include_in_schema=False)
    def health():
        return {"status": "ok"}

    for r in (auth.router, admin.router, gym.router, billing.router, classes.router,
              programs.router, ops.router, engage.router, public.api):
        app.include_router(r, prefix="/api")
    app.include_router(public.pages)
    return app
