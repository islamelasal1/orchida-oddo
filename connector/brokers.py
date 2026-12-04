"""Pluggable message brokers for the durable job queue.

Spec: "a flexible message queue (Redis / RabbitMQ) preserves data so it is not
lost on network slowness or outages" + horizontal worker scaling.

* DBBroker (default): the database `jobs` table is the queue — atomic claiming,
  zero external dependencies, restart-safe. Ideal for dev/demo/single node.
* RedisBroker: a true Redis-backed reliable queue (ready list + delayed sorted
  set + processing list, RPOPLPUSH claim, promoter for backoff scheduling,
  crash recovery). The DB remains the source of truth for job state/audit; Redis
  carries the dispatch signal so many worker nodes share one queue.

Select with ORCHIDA_BROKER=db|redis and ORCHIDA_REDIS_URL. RabbitMQ can be added
by implementing the same Broker protocol (pika); the contract is identical.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone
from typing import Protocol

from sqlalchemy import event
from sqlalchemy.orm import Session

from .models import Job, utcnow

log = logging.getLogger("orchida.broker")


def _ts(dt: datetime | None) -> float:
    if dt is None:
        return time.time()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


class Broker(Protocol):
    def start(self) -> None: ...
    def stop(self) -> None: ...
    def recover(self, sessions) -> None: ...
    def enqueue(self, job_id: int, run_at: datetime | None) -> None: ...
    def claim(self, session: Session, worker: str) -> Job | None: ...
    def schedule(self, job_id: int, run_at: datetime | None) -> None: ...
    def ack(self, job_id: int) -> None: ...


# --- Post-commit dispatch ----------------------------------------------------
# enqueue() runs inside the caller's transaction; the Redis push must happen
# only AFTER commit so a worker never pops a job whose row is not yet visible.
# Pushes are collected on session.info and flushed by this global hook.


@event.listens_for(Session, "after_commit")
def _flush_broker_pushes(session: Session) -> None:
    pushes = session.info.pop("_orchida_broker_pushes", None)
    if not pushes:
        return
    for broker, job_id, run_at in pushes:
        try:
            broker.enqueue(job_id, run_at)
        except Exception:  # noqa: BLE001 — dispatch failure must not lose the DB row
            log.exception("Broker enqueue failed for job %s (row is durable; recover will re-dispatch)", job_id)


def register_push(session: Session, broker: "Broker | None", job_id: int, run_at: datetime | None) -> None:
    if broker is None:
        return
    session.info.setdefault("_orchida_broker_pushes", []).append((broker, job_id, run_at))


# --- DB broker ----------------------------------------------------------------


class DBBroker:
    """The database table is the queue (default)."""

    def start(self) -> None:
        pass

    def stop(self) -> None:
        pass

    def recover(self, sessions) -> None:
        from .queue import recover_stale

        with sessions() as s:
            n = recover_stale(s)
            if n:
                log.info("DB broker recovered %s stale jobs", n)

    def enqueue(self, job_id: int, run_at: datetime | None) -> None:
        pass  # row already durable

    def claim(self, session: Session, worker: str) -> Job | None:
        from .queue import claim_next

        return claim_next(session, worker)

    def schedule(self, job_id: int, run_at: datetime | None) -> None:
        pass  # run_at persisted on the row

    def ack(self, job_id: int) -> None:
        pass


# --- Redis broker ---------------------------------------------------------------


class RedisBroker:
    def __init__(self, client=None, url: str = "redis://localhost:6379/0", namespace: str = "orchida"):
        if client is None:
            try:
                import redis  # optional dependency: pip install .[redis]
            except ImportError as exc:  # pragma: no cover
                raise RuntimeError("ORCHIDA_BROKER=redis requires the redis client: pip install '.[redis]'") from exc

            client = redis.Redis.from_url(url, decode_responses=True)
        self.r = client
        self.ns = namespace
        self.ready = f"{namespace}:queue:ready"
        self.delayed = f"{namespace}:queue:delayed"
        self.processing = f"{namespace}:queue:processing"
        self._stop = threading.Event()
        self._promoter: threading.Thread | None = None

    # lifecycle
    def start(self) -> None:
        self._promoter = threading.Thread(target=self._promote_loop, daemon=True, name="redis-promoter")
        self._promoter.start()

    def stop(self) -> None:
        self._stop.set()
        if self._promoter:
            self._promoter.join(timeout=2)

    def recover(self, sessions) -> None:
        # Re-dispatch anything left in-flight by a crashed worker.
        ids = self.r.lrange(self.processing, 0, -1)
        if ids:
            pipe = self.r.pipeline()
            for jid in ids:
                pipe.lpush(self.ready, jid)
            pipe.delete(self.processing)
            pipe.execute()
            log.info("Redis broker re-dispatched %s in-flight jobs", len(ids))
        from .queue import recover_stale

        with sessions() as s:
            recover_stale(s)

    # dispatch
    def enqueue(self, job_id: int, run_at: datetime | None) -> None:
        if run_at is not None and _ts(run_at) > time.time():
            self.r.zadd(self.delayed, {str(job_id): _ts(run_at)})
        else:
            self.r.lpush(self.ready, str(job_id))

    def schedule(self, job_id: int, run_at: datetime | None) -> None:
        # retry: leave the processing list, (re)enter delayed/ready
        self.r.lrem(self.processing, 1, str(job_id))
        self.enqueue(job_id, run_at)

    def ack(self, job_id: int) -> None:
        self.r.lrem(self.processing, 1, str(job_id))

    def _promote(self) -> int:
        now = time.time()
        due = self.r.zrangebyscore(self.delayed, "-inf", now)
        moved = 0
        for jid in due:
            if self.r.zrem(self.delayed, jid):  # atomic: only one promoter wins
                self.r.lpush(self.ready, jid)
                moved += 1
        return moved

    def _promote_loop(self) -> None:
        while not self._stop.is_set():
            try:
                self._promote()
            except Exception:  # noqa: BLE001
                log.exception("Redis promoter error")
            self._stop.wait(0.2)

    def claim(self, session: Session, worker: str) -> Job | None:
        self._promote()
        jid = self.r.rpoplpush(self.ready, self.processing)
        if jid is None:
            return None
        job = session.get(Job, int(jid))
        if job is None:
            # Row not committed yet (race) — re-dispatch shortly; cap ghosts.
            ghosts = self.r.incr(f"{self.ns}:ghost:{jid}")
            self.r.expire(f"{self.ns}:ghost:{jid}", 60)
            self.r.lrem(self.processing, 1, jid)
            if ghosts < 40:
                self.r.zadd(self.delayed, {jid: time.time() + 0.5})
            return None
        if job.state != "pending":
            self.r.lrem(self.processing, 1, jid)  # stale duplicate dispatch
            return None
        job.state = "running"
        job.locked_by = worker
        job.updated_at = utcnow()
        session.commit()
        return job


def make_broker(settings) -> Broker:
    kind = getattr(settings, "broker", "db")
    if kind == "redis":
        return RedisBroker(url=getattr(settings, "redis_url", "redis://localhost:6379/0"))
    return DBBroker()
