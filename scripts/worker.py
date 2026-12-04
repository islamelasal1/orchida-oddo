#!/usr/bin/env python3
"""Standalone worker node — horizontal scaling for the connector.

Run any number of these processes (on any host that shares the database) to
add processing capacity; jobs are claimed atomically so work is never
duplicated. The API server keeps its own embedded workers too.

    ORCHIDA_WORKERS=4 python3 scripts/worker.py

With the default DB-backed queue this works out of the box; for Redis/RabbitMQ
deployments see docs/ARCHITECTURE.md (same Job contract).
"""
from __future__ import annotations

import logging
import signal
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from connector.app import build_context  # noqa: E402
from connector.config import Settings  # noqa: E402
from connector.db import Base, ensure_columns, make_engine, make_sessionmaker  # noqa: E402
from connector.orchestrator import process_job  # noqa: E402
from connector.queue import WorkerPool  # noqa: E402
from connector.security import init_crypto  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("orchida.worker-node")


def main() -> None:
    settings = Settings().finalize()
    init_crypto(settings.fernet_key)
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    ensure_columns(engine)
    sessions = make_sessionmaker(engine)
    ctx = build_context(settings, sessions)
    pool = WorkerPool(sessions, handler=lambda s, j, w: process_job(s, j, w, ctx),
                      count=settings.worker_count, poll_interval=settings.poll_interval, name="node", broker=ctx.broker)
    pool.start()
    log.info("Worker node started: %s workers, db=%s", settings.worker_count, settings.database_url)

    stop = {"flag": False}

    def _sig(_signum, _frame):
        stop["flag"] = True

    signal.signal(signal.SIGTERM, _sig)
    signal.signal(signal.SIGINT, _sig)
    try:
        while not stop["flag"]:
            time.sleep(0.5)
    finally:
        pool.stop()
        log.info("Worker node stopped")


if __name__ == "__main__":
    main()
