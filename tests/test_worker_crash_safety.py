"""Unexpected handler exceptions must not strand documents indefinitely."""
import time

from sqlalchemy import select

from connector.models import AuditEvent, Company, Document, Job
from connector.orchestrator import create_outbound
from connector.queue import WorkerPool
from conftest import invoice_payload


def test_exhausted_worker_crashes_dead_letter_document(env, company):
    with env.sessions() as session:
        c = session.get(Company, company['id'])
        doc = create_outbound(session, env.ctx, c, invoice_payload())
        doc_id = doc.id
        session.commit()
    calls = []
    def failing_handler(session, job, worker):
        calls.append(job.id)
        raise RuntimeError('injected unexpected error')
    pool = WorkerPool(env.sessions, failing_handler, count=1, poll_interval=.01)
    pool.start()
    try:
        end = time.monotonic() + 5
        while time.monotonic() < end:
            with env.sessions() as session:
                job = session.scalar(select(Job).where(Job.document_id == doc_id))
                if job.state == 'dead':
                    break
            time.sleep(.02)
        with env.sessions() as session:
            job = session.scalar(select(Job).where(Job.document_id == doc_id))
            doc = session.get(Document, doc_id)
            assert job.state == 'dead' and job.locked_by is None
            assert job.attempts == job.max_attempts == len(calls)
            assert doc.state == 'dead_letter' and doc.attempts == job.attempts
            assert 'Worker crashed repeatedly' in doc.last_error
            event = session.scalar(select(AuditEvent).where(AuditEvent.document_id == doc_id,
                                                           AuditEvent.action == 'worker_crash_exhausted'))
            assert event and event.detail['attempts'] == job.attempts
    finally:
        pool.stop()
