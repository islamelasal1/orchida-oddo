import pytest

from connector.models import Document
from connector.state import DocState, InvalidTransition, transition


def mk(state):
    return Document(id="x", company_id=1, direction="outbound", doc_type="invoice", name="T", state=state)


def test_happy_path_transitions():
    d = mk("posted")
    for to in ["queued", "preparing", "signed", "submitted", "synced", "accepted"]:
        transition(d, to)
    assert d.state == "accepted"
    assert d.submitted_at is not None and d.finalized_at is not None


def test_illegal_transition_rejected():
    d = mk("posted")
    with pytest.raises(InvalidTransition):
        transition(d, "accepted")  # cannot skip the pipeline
    d2 = mk("accepted")
    with pytest.raises(InvalidTransition):
        transition(d2, "queued")  # final state is immutable


def test_dlq_and_resend_paths():
    d = mk("preparing")
    transition(d, "dead_letter")
    transition(d, "queued")  # selective resend
    assert d.state == "queued"
    r = mk("rejected")
    transition(r, "queued")
    assert r.state == "queued"


def test_retry_loop():
    d = mk("signed")
    transition(d, "retrying")
    transition(d, "preparing")
    transition(d, "signed")
    assert d.state == "signed"


def test_inbound_path():
    d = mk("received")
    transition(d, "preparing")
    transition(d, "bill_created")
    assert d.finalized_at is not None
