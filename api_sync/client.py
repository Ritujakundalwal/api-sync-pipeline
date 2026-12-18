"""HTTP client: pagination, auth, retries with exponential backoff, rate limiting."""
import time

import requests

from .links import next_link
from .ratelimit import TokenBucket

RETRY_STATUSES = {429, 500, 502, 503, 504}


class ApiError(Exception):
    pass


class ApiClient:
    def __init__(self, token=None, session=None, limiter=None, max_retries=4,
                 backoff=1.0, sleep=time.sleep):
        self.session = session or requests.Session()
        self.limiter = limiter or TokenBucket(rate=5, capacity=5)
        self.max_retries = max_retries
        self.backoff = backoff
        self._sleep = sleep
        self.headers = {"Accept": "application/vnd.github+json"}
        if token:
            self.headers["Authorization"] = f"Bearer {token}"

    def _get(self, url, params=None):
        for attempt in range(self.max_retries + 1):
            self.limiter.acquire()
            try:
                resp = self.session.get(url, headers=self.headers, params=params, timeout=30)
            except requests.ConnectionError:
                resp = None
            if resp is not None and resp.status_code not in RETRY_STATUSES:
                if resp.status_code >= 400:
                    raise ApiError(f"{resp.status_code} for {url}")
                return resp
            if attempt == self.max_retries:
                break
            delay = self.backoff * (2 ** attempt)          # 1s, 2s, 4s, 8s
            if resp is not None and resp.headers.get("Retry-After"):
                delay = max(delay, float(resp.headers["Retry-After"]))
            self._sleep(delay)
        raise ApiError(f"gave up after {self.max_retries + 1} attempts: {url}")

    def pages(self, url, params=None):
        """Yield the JSON list of each page, following rel="next" links."""
        while url:
            resp = self._get(url, params)
            yield resp.json()
            url = next_link(resp.headers.get("Link"))
            params = None   # the next URL already carries its query string
