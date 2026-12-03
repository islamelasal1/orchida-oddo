from connector.retry import backoff_delay, next_run_at
from connector.models import utcnow


def test_exponential_growth():
    # base=2, jitter in [0,1): attempt n -> [2*2^(n-1), 2*2^(n-1)+1)
    for attempt, expected in [(1, 2), (2, 4), (3, 8), (4, 16)]:
        d = backoff_delay(attempt, base=2.0, cap=300.0)
        assert expected <= d < expected + 1.0


def test_cap():
    assert backoff_delay(20, base=2.0, cap=300.0) == 300.0


def test_next_run_at_future():
    assert next_run_at(1, base=0.01) > utcnow()
