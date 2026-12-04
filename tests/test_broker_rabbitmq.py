"""RabbitMQ broker tested with an in-memory fake pika channel (no server needed).

The fake models the subset the broker uses: durable ready queue, a delayed queue
with per-message TTL that dead-letters back to ready, manual ack / requeue.
"""
import time
from datetime import timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from connector import orchestrator
from connector.brokers import RabbitMQBroker
from connector.db import Base, make_engine, make_sessionmaker
from connector.models import Company, Document, Job, utcnow
from connector.queue import WorkerPool
from conftest import invoice_payload


class FakeChannel:
    def __init__(self):
        self.queues = {}
        self.dlx = {}
        self.unacked = {}
        self._tag = 0

    def queue_declare(self, queue, durable=False, arguments=None):
        self.queues.setdefault(queue, [])
        if arguments and arguments.get("x-dead-letter-routing-key"):
            self.dlx[queue] = arguments["x-dead-letter-routing-key"]

    def basic_publish(self, exchange, routing_key, body, properties=None):
        exp = getattr(properties, "expiration", None)
        self.queues.setdefault(routing_key, []).append([body, int(exp) if exp else None, time.time()])

    def _promote(self):
        now = time.time()
        for q, target in self.dlx.items():
            keep = []
            for body, exp, t in self.queues.get(q, []):
                if exp is not None and (now - t) * 1000 >= exp:
                    self.queues.setdefault(target, []).append([body, None, now])
                else:
                    keep.append([body, exp, t])
            self.queues[q] = keep

    def basic_get(self, queue, auto_ack=False):
        self._promote()
        lst = self.queues.get(queue, [])
        if not lst:
            return (None, None, None)
        body, _exp, _t = lst.pop(0)
        self._tag += 1
        if not auto_ack:
            self.unacked[self._tag] = (queue, body)
        return (SimpleNamespace(delivery_tag=self._tag), None, body)

    def basic_ack(self, tag):
        self.unacked.pop(tag, None)

    def basic_nack(self, tag, requeue=False):
        item = self.unacked.pop(tag, None)
        if item and requeue:
            q, body = item
            self.queues.setdefault(q, []).append([body, None, time.time()])

    def close(self):
        pass


class FakeConnection:
    def __init__(self):
        self._ch = FakeChannel()

    def channel(self):
        return self._ch

    def close(self):
        pass


@pytest.fixture
def conn():
    return FakeConnection()


def test_rabbitmq_primitives(conn):
    b = RabbitMQBroker(connection=conn, namespace="unit")
    ch = conn._ch
    b.enqueue(1, None)
    b.enqueue(2, utcnow() + timedelta(seconds=30))
    assert len(ch.queues[b.ready]) == 1
    assert len(ch.queues[b.delayed]) == 1
    # claim moves to unacked (manual ack)
    with_session = None
    method, _p, body = ch.basic_get(b.ready, auto_ack=False)
    assert int(body) == 1 and method.delivery_tag in ch.unacked
    b._pending[1] = method.delivery_tag
    b.ack(1)
    assert ch.unacked == {}
    # schedule (retry) acks current + re-enters delayed
    b.enqueue(3, None)
    m2, _, _ = ch.basic_get(b.ready, auto_ack=False)
    b._pending[3] = m2.delivery_tag
    b.schedule(3, utcnow() + timedelta(seconds=10))
    assert 3 not in b._pending
    assert any(int(it[0]) == 3 for it in ch.queues[b.delayed])
    # TTL promotion back to ready when due
    ch.queues[b.delayed].append([b"9", 1, time.time() - 1])
    ch._promote()
    assert any(int(it[0]) == 9 for it in ch.queues[b.ready])


def test_rabbitmq_recover_runs_db_recovery(conn):
    b = RabbitMQBroker(connection=conn, namespace="rec")
    eng = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    sessions = make_sessionmaker(eng)
    b.recover(sessions)  # no exception; DB stale recovery invoked


def _wait_state(env, doc_id, target, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        with env.sessions() as s:
            d = s.get(Document, doc_id)
            if d and d.state in target:
                return d.state
        time.sleep(0.05)
    raise AssertionError(f"doc {doc_id} not in {target}")


def test_end_to_end_with_rabbitmq_broker(env, company, conn):
    env.ctx.broker = RabbitMQBroker(connection=conn, namespace="e2e")
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        doc = orchestrator.create_outbound(s, env.ctx, c, invoice_payload())
        s.commit()
        doc_id = doc.id
    assert conn._ch.queues[env.ctx.broker.ready]  # post-commit dispatched
    pool = WorkerPool(env.sessions, handler=lambda s, j, w: orchestrator.process_job(s, j, w, env.ctx),
                      count=1, poll_interval=0.05, broker=env.ctx.broker)
    pool.start()
    try:
        assert _wait_state(env, doc_id, {"accepted"}) == "accepted"
    finally:
        pool.stop()
    assert conn._ch.unacked == {}  # acked


def test_rabbitmq_broker_retry_backoff(env, company, conn):
    env.ctx.broker = RabbitMQBroker(connection=conn, namespace="retry")
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        doc = orchestrator.create_outbound(s, env.ctx, c, invoice_payload(simulate="flaky"))
        s.commit()
        doc_id = doc.id
    pool = WorkerPool(env.sessions, handler=lambda s, j, w: orchestrator.process_job(s, j, w, env.ctx),
                      count=1, poll_interval=0.05, broker=env.ctx.broker)
    pool.start()
    try:
        assert _wait_state(env, doc_id, {"accepted"}) == "accepted"
    finally:
        pool.stop()
    with env.sessions() as s:
        d = s.get(Document, doc_id)
        assert d.attempts == 2
        job = s.scalar(select(Job).where(Job.document_id == doc_id))
        assert job.state == "done"
