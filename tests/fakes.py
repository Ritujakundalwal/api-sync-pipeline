"""Tiny fake HTTP layer so tests run offline and instantly."""
import requests


class FakeResp:
    def __init__(self, status=200, body=None, headers=None):
        self.status_code, self._body, self.headers = status, body if body is not None else [], headers or {}

    def json(self):
        return self._body


class FakeSession:
    """Returns queued responses in order; records every call."""
    def __init__(self, responses):
        self.queue, self.calls = list(responses), []

    def get(self, url, headers=None, params=None, timeout=None):
        self.calls.append((url, params, headers))
        item = self.queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def issue(i, updated, **kw):
    d = {"id": i, "number": i, "title": f"Issue {i}", "state": "open",
         "user": {"login": "rituja"}, "labels": [{"name": "bug"}],
         "created_at": "2026-01-01T00:00:00Z", "updated_at": updated}
    d.update(kw)
    return d


NO_SLEEP = lambda s: None
Conn = requests.ConnectionError
