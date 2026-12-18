"""Incremental sync orchestration."""
from dataclasses import dataclass


@dataclass
class SyncResult:
    pages: int = 0
    fetched: int = 0
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    skipped_prs: int = 0


def sync_issues(client, store, repo, base="https://api.github.com"):
    """Pull issues for `repo` ("owner/name") updated since the saved cursor.

    - The cursor (max updated_at seen) is saved after every page, so a crash
      resumes where it stopped instead of starting over.
    - The API's `since` filter is inclusive, so the boundary record can come back
      again; upserts make that harmless (idempotent).
    - GitHub's issues endpoint also returns pull requests; they are skipped.
    """
    key = f"issues:{repo}"
    cursor = store.get_cursor(key)
    params = {"state": "all", "per_page": 100, "sort": "updated", "direction": "asc"}
    if cursor:
        params["since"] = cursor
    result = SyncResult()
    seen = set()                     # hash set: O(1) per-run dedupe of ids
    for page in client.pages(f"{base}/repos/{repo}/issues", params):
        result.pages += 1
        newest = cursor
        for rec in page:
            result.fetched += 1
            if "pull_request" in rec:
                result.skipped_prs += 1
                continue
            if rec["id"] in seen:
                continue
            seen.add(rec["id"])
            outcome = store.upsert_issue(rec)       # 'inserted' | 'updated' | 'unchanged'
            setattr(result, outcome, getattr(result, outcome) + 1)
            ts = rec.get("updated_at")
            if ts and (newest is None or ts > newest):
                newest = ts
        store.commit()
        if newest and newest != cursor:
            store.set_cursor(key, newest)
            cursor = newest
    return result
