"""FastAPI application factory + lifecycle (workers, simulator, autopilot)."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from . import app_settings, mapping, orchestrator, webhooks
from .api import router
from .config import Settings
from .db import Base, ensure_columns, make_engine, make_sessionmaker
from .models import ApiKey
from .notifications import CertificateChecker
from .odoo_client import JsonRpcOdooClient, RoutingOdooClient, SimulatedOdoo
from .orchida_client import HttpOrchidaClient, SimulatedOrchida
from .queue import WorkerPool
from .security import hash_key, init_crypto
from .state import InvalidTransition

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("orchida.app")


def build_context(settings: Settings, sessions) -> orchestrator.Context:
    """Wire the pipeline context (shared by the API app and standalone workers)."""
    ctx = orchestrator.Context(settings=settings, sessions=sessions, orchida=None, odoo=None)
    if settings.transport == "sim":
        ctx.orchida = SimulatedOrchida(
            sessions, settings,
            deliver_callback=lambda cid, ev: webhooks.deliver_local(ctx, cid, ev),
            inline_callbacks=settings.sim_inline,
        )
    else:
        ctx.orchida = HttpOrchidaClient(settings.orchida_base_url, settings.orchida_tls_cert or None, settings.orchida_tls_key or None)
    ctx.odoo = RoutingOdooClient(SimulatedOdoo(sessions), JsonRpcOdooClient(), demo=settings.demo_mode)
    from .brokers import make_broker

    ctx.broker = make_broker(settings)
    return ctx


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = (settings or Settings()).finalize()
    init_crypto(settings.fernet_key)
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    ensure_columns(engine)
    sessions = make_sessionmaker(engine)

    # Bootstrap the dashboard admin key + correct legacy mapping codes.
    with sessions() as s:
        if not s.scalar(select(ApiKey).where(ApiKey.key_hash == hash_key(settings.admin_token))):
            s.add(ApiKey(company_id=None, role="admin", label="Dashboard admin",
                         key_hash=hash_key(settings.admin_token), prefix=settings.admin_token[:12]))
        mapping.correct_legacy_codes(s)
        mapping.backfill_defaults(s)
        app_settings.seed_default_country(s, settings)
        s.commit()

    ctx = build_context(settings, sessions)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pool = WorkerPool(sessions, handler=lambda s, j, w: orchestrator.process_job(s, j, w, ctx),
                          count=settings.worker_count, poll_interval=settings.poll_interval, broker=ctx.broker)
        pool.start()
        app.state.pool = pool
        app.state.autopilot_enabled = settings.autopilot and settings.demo_mode
        app.state.demo_keys = {}
        if settings.demo_mode:
            from .demo import Autopilot, seed_demo

            with sessions() as s:
                app.state.demo_keys = seed_demo(s, ctx)
            autopilot = Autopilot(ctx, app.state, interval=settings.autopilot_interval)
            autopilot.start()
            app.state.autopilot = autopilot
        cert_checker = CertificateChecker(ctx, interval=settings.cert_check_interval)
        cert_checker.start()
        app.state.cert_checker = cert_checker
        log.info("Orchida Odoo Connector started (demo=%s transport=%s workers=%s)",
                 settings.demo_mode, settings.transport, settings.worker_count)
        yield
        if getattr(app.state, "autopilot", None):
            app.state.autopilot.stop()
        cert_checker.stop()
        pool.stop()

    app = FastAPI(title="Orchida Odoo Connector", version="1.0.0", lifespan=lifespan)
    app.state.ctx = ctx
    app.state.sessions = sessions
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"], allow_credentials=False,
    )

    @app.exception_handler(InvalidTransition)
    async def _invalid_transition(request: Request, exc: InvalidTransition):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(ValueError)
    async def _value_error(request: Request, exc: ValueError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.get("/healthz")
    def healthz():
        return {"ok": True, "service": "orchida-odoo-connector", "demo": settings.demo_mode}

    app.include_router(router)

    web_dir = Path(__file__).parent / "web"
    if web_dir.exists():
        app.mount("/", StaticFiles(directory=str(web_dir), html=True), name="dashboard")

    return app
