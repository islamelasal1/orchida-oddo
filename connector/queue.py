"""Durable job queue + background worker pool.

Spec: asynchronous, message-driven core; heavy work (mapping, signing,
submission) happens on background workers so Odoo stays responsive; the queue
must not lose data on restarts or network outages; horizontal scaling by adding
workers.

The default broker is database-backed (SQLite/Postgres) with atomic claiming —
durable, restart-safe and dependency-free, ideal for dev/demo and small sites.
In production the same Job contract is served by Redis/RabbitMQ + Celery/RQ
(see docs/ARCHITECTURE.md); workers are stateless and can be scaled out.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from .models import Job, utcnow

log = logging.getLogger("orchida.queue")


def enqueue(session: Session, document_id: str, kind: str, max_attempts: int = 5,
            run_at: datetime | None = None, broker=None) -> Job:
    job = Job(document_id=document_id, kind=kind, max_attempts=max_attempts, run_at=run_at or utcnow())
    session.add(job)
    session.flush()
    if broker is not None:
        from .brokers import register_push

        register_push(session, broker, job.id, job.run_at)
    return job


def claim_next(session: Session, worker_name: str) -> Job | None:
    """Atomically claim the next due job (safe across threads/processes)."""
    now = utcnow()
    candidate = session.scalar(
        select(Job.id)
        .where(Job.state == "pending", Job.run_at <= now)
        .order_by(Job.run_at, Job.id)
        .limit(1)
    )
    if candidate is None:
        return None
    res = session.execute(
        update(Job)
        .where(Job.id == candidate, Job.state == "pending")
        .values(state="running", locked_by=worker_name, updated_at=now)
    )
    session.commit()
    if res.rowcount == 0:
        return None  # someone else claimed it
    return session.get(Job, candidate)


def recover_stale(session: Session) -> int:
    """On startup, requeue jobs left 'running' by a crashed worker."""
    res = session.execute(
        update(Job).where(Job.state == "running").values(state="pending", locked_by=None, updated_at=utcnow())
    )
    session.commit()
    return res.rowcount


class WorkerPool:
    def __init__(self, sessions: sessionmaker, handler, count: int = 2, poll_interval: float = 0.25,
                 name: str = "worker", broker=None):
        self.sessions = sessions
        self.handler = handler  # handler(session, job, worker_name) -> None (commits)
        self.count = count
        self.poll_interval = poll_interval
        self.name = name
        from .brokers import DBBroker

        self.broker = broker if broker is not None else DBBroker()
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []

    def start(self) -> None:
        self.broker.recover(self.sessions)
        self.broker.start()
        for i in range(self.count):
            t = threading.Thread(target=self._run, args=(f"{self.name}-{i + 1}",), daemon=True, name=f"{self.name}-{i + 1}")
            t.start()
            self._threads.append(t)

    def stop(self, timeout: float = 3.0) -> None:
        self._stop.set()
        for t in self._threads:
            t.join(timeout=timeout)
        self.broker.stop()

    def _finalize(self, job_id: int) -> None:
        """Tell the broker the job's post-processing disposition."""
        with self.sessions() as s:
            j = s.get(Job, job_id)
            state, run_at = (j.state, j.run_at) if j is not None else ("dead", None)
        if state == "pending":
            self.broker.schedule(job_id, run_at)
        elif state in ("done", "dead"):
            self.broker.ack(job_id)

    def _run(self, worker_name: str) -> None:
        while not self._stop.is_set():
            try:
                with self.sessions() as session:
                    job = self.broker.claim(session, worker_name)
                    if job is None:
                        self._stop.wait(self.poll_interval)
                        continue
                    job_id = job.id
                    try:
                        self.handler(session, job, worker_name)
                        session.commit()
                    except Exception:  # noqa: BLE001 — safety net: never lose a job
                        session.rollback()
                        log.exception("Worker %s crashed on job %s", worker_name, job_id)
                        with self.sessions() as s2:
                            j = s2.get(Job, job_id)
                            if j is not None and j.state == "running":
                                j.attempts += 1
                                j.last_error = "worker crash (see logs)"
                                if j.attempts >= j.max_attempts:
                                    j.state = "dead"
                                    # The handler transaction was rolled back. Do
                                    # not leave its document stuck in queued or
                                    # retrying after the final worker crash.
                                    from . import audit
                                    from .models import Document
                                    from .state import DocState, FINAL_STATES, TRANSITIONS, transition

                                    doc = s2.get(Document, j.document_id)
                                    if doc is not None and doc.state not in {x.value for x in FINAL_STATES}:
                                        if DocState.DEAD_LETTER in TRANSITIONS.get(doc.state, set()):
                                            frm, to = transition(doc, DocState.DEAD_LETTER)
                                            doc.attempts = j.attempts
                                            doc.last_error = "Worker crashed repeatedly; see server logs"
                                            audit.record(s2, company_id=doc.company_id, document_id=doc.id,
                                                         actor=worker_name, action="worker_crash_exhausted",
                                                         from_state=frm, to_state=to,
                                                         detail={"job_id": j.id, "attempts": j.attempts})
                                else:
                                    j.state = "pending"
                                    j.run_at = utcnow()
                                j.locked_by = None
                                s2.commit()
                    self._finalize(job_id)
            except Exception:  # noqa: BLE001
                log.exception("Worker loop error")
                time.sleep(self.poll_interval)
