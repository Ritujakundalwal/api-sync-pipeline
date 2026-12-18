import pytest
from api_sync.ratelimit import TokenBucket
from api_sync.links import next_link


class Clock:
    def __init__(self): self.t = 0.0
    def __call__(self): return self.t
    def sleep(self, s): self.t += s


def test_bucket_allows_burst_then_waits():
    c = Clock(); b = TokenBucket(rate=2, capacity=2, clock=c, sleep=c.sleep)
    assert b.acquire() == 0 and b.acquire() == 0      # burst of 2 is free
    assert b.acquire() == pytest.approx(0.5)           # 3rd waits 1/rate seconds


def test_bucket_refills_over_time_but_not_past_capacity():
    c = Clock(); b = TokenBucket(rate=1, capacity=2, clock=c, sleep=c.sleep)
    b.acquire(); b.acquire(); c.t += 100
    assert b.acquire() == 0 and b.acquire() == 0 and b.acquire() > 0


def test_bucket_rejects_bad_config():
    with pytest.raises(ValueError): TokenBucket(rate=0, capacity=1)


def test_next_link_found_and_missing():
    h = '<https://x/p?page=2>; rel="next", <https://x/p?page=9>; rel="last"'
    assert next_link(h) == "https://x/p?page=2"
    assert next_link('<https://x/p?page=1>; rel="prev"') is None
    assert next_link(None) is None
