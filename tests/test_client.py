import pytest
from api_sync.client import ApiClient, ApiError
from api_sync.ratelimit import TokenBucket
from tests.fakes import FakeResp, FakeSession, NO_SLEEP, Conn


def mk(responses, **kw):
    s = FakeSession(responses)
    return ApiClient(token="t0k", session=s, limiter=TokenBucket(1000, 1000),
                     sleep=kw.pop("sleep", NO_SLEEP), **kw), s


def test_follows_pagination_and_sends_auth():
    c, s = mk([FakeResp(body=[1], headers={"Link": '<https://a/2>; rel="next"'}),
               FakeResp(body=[2], headers={"Link": '<https://a/3>; rel="next"'}),
               FakeResp(body=[3])])
    assert list(c.pages("https://a/1")) == [[1], [2], [3]]
    assert [x[0] for x in s.calls] == ["https://a/1", "https://a/2", "https://a/3"]
    assert s.calls[0][2]["Authorization"] == "Bearer t0k"


def test_retries_with_exponential_backoff_then_succeeds():
    sleeps = []
    c, s = mk([FakeResp(503), Conn(), FakeResp(500), FakeResp(body=["ok"])], sleep=sleeps.append)
    assert list(c.pages("https://a/1")) == [["ok"]]
    assert sleeps == [1.0, 2.0, 4.0]


def test_honors_retry_after_header():
    sleeps = []
    c, _ = mk([FakeResp(429, headers={"Retry-After": "30"}), FakeResp(body=[])], sleep=sleeps.append)
    list(c.pages("https://a/1"))
    assert sleeps == [30.0]


def test_gives_up_after_max_retries():
    c, s = mk([FakeResp(500)] * 3, max_retries=2)
    with pytest.raises(ApiError, match="gave up"):
        list(c.pages("https://a/1"))
    assert len(s.calls) == 3


def test_client_error_is_not_retried():
    c, s = mk([FakeResp(404)])
    with pytest.raises(ApiError, match="404"):
        list(c.pages("https://a/1"))
    assert len(s.calls) == 1
