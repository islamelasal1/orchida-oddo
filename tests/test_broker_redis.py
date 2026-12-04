import time
from datetime import timedelta

import fakeredis
import pytest
from sqlalchemy import select

from connector import orchestrator
from connector.brokers import RedisBroker
from connector.models import Company, Document, Job, utcnow
from connector.queue import WorkerPool, enqueue
from conftest import invoice_payload


@pytest.fixture
def fake():
    return fakeredis.FakeStrictRedis(decode_responses=True)


def test_redis_primitives(fake):
    b = RedisBroker(client=fake, namespace="unit")
    b.enqueue(1, None)
    b.enqueue(2, utcnow() + timedelta(seconds=30))  # delayed
    assert fake.lrange(b.ready, 0, -1) == ["1"]
    assert fake.zcard(b.delayed) == 1
    # claim moves to processing
    with_session = None
    jid = fake.rpoplpush(b.ready, b.processing)
    assert jid == "1" and fake.lrange(b.processing, 0, -1) == ["1"]
    b.ack(1)
    assert fake.lrange(b.processing, 0, -1) == []
    # schedule (retry) re-enters delayed
    fake.lpush(b.processing, "2")
    b.schedule(2, utcnow() + timedelta(seconds=10))
    assert fake.lrange(b.processing, 0, -1) == []
    assert fake.zcard(b.delayed) == 1
    # promote only moves due items
    assert b._promote() == 0
    fake.zadd(b.delayed, {"3": time.time() - 1})
    assert b._promote() == 1
    assert "3" in fake.lrange(b.ready, 0, -1)


def test_redis_recover_requeues_inflight(fake):
    b = RedisBroker(client=fake, namespace="rec")
    fake.lpush(b.processing, "7", "8")
    # recover needs a sessions factory; use a tiny stub that yields a real session
    from connector.db import make_engine, make_sessionmaker, Base

    eng = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    sessions = make_sessionmaker(eng)
    b.recover(sessions)
    assert set(fake.lrange(b.ready, 0, -1)) == {"7", "8"}
    assert fake.lrange(b.processing, 0, -1) == []


def _wait_state(env, doc_id, target, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        with env.sessions() as s:
            d = s.get(Document, doc_id)
            if d and d.state in target:
                return d.state
        time.sleep(0.05)
    raise AssertionError(f"doc {doc_id} not in {target}")


def test_end_to_end_with_redis_broker(env, company, fake):
    env.ctx.broker = RedisBroker(client=fake, namespace="e2e")
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        doc = orchestrator.create_outbound(s, env.ctx, c, invoice_payload())
        s.commit()
        doc_id = doc.id
    # the post-commit hook dispatched to Redis
    assert fake.lrange(env.ctx.broker.ready, 0, -1)
    pool = WorkerPool(env.sessions, handler=lambda s, j, w: orchestrator.process_job(s, j, w, env.ctx),
                      count=1, poll_interval=0.05, broker=env.ctx.broker)
    pool.start()
    try:
        assert _wait_state(env, doc_id, {"accepted"}) == "accepted"
    finally:
        pool.stop()
    assert fake.lrange(env.ctx.broker.processing, 0, -1) == []  # acked


def test_redis_broker_retry_backoff(env, company, fake):
    env.ctx.broker = RedisBroker(client=fake, namespace="retry")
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
        assert d.attempts == 2  # two transient failures scheduled through the delayed set
        job = s.scalar(select(Job).where(Job.document_id == doc_id))
        assert job.state == "done"
