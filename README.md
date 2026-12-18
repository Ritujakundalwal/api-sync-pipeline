# api-sync-pipeline

A small connector that pulls a **paginated, authenticated REST API** (GitHub issues) and
keeps a local **SQLite** table in sync **incrementally**, safely re-runnable, and tolerant of
flaky networks and changing API fields.

It is a miniature version of what a data-integration engineer builds: fetch from a SaaS API,
handle auth, pagination, rate limits and failures, normalise JSON, load it, and prove it
with tests.

## What it does

| Concern | How it is handled | File |
|---|---|---|
| Auth | Bearer token from `GITHUB_TOKEN` env var | `client.py` |
| Pagination | Follows the HTTP `Link: rel="next"` header until there is none | `links.py`, `client.py` |
| Rate limiting | Hand-written token bucket (O(1) per call) | `ratelimit.py` |
| Failures | Retries 429/5xx/connection errors with exponential backoff (1s, 2s, 4s...), honours `Retry-After`, fails fast on 4xx | `client.py` |
| Incremental sync | Saves the newest `updated_at` as a cursor, sends it as `since` next run | `sync.py`, `store.py` |
| Idempotency | `INSERT ... ON CONFLICT DO UPDATE`: re-running never duplicates | `store.py` |
| Crash safety | Cursor checkpointed after every page, so a crash resumes mid-way | `sync.py` |
| Schema drift | Fields read with `.get()`; full JSON kept in a `raw` column | `store.py` |
| De-duplication | Per-run hash set of ids; pull requests skipped | `sync.py` |

## Architecture

```
CLI -> sync_issues -> ApiClient.pages() -> TokenBucket -> HTTP (retry/backoff)
                   \-> Store.upsert_issue() -> SQLite (issues, sync_state)
```

## Run it

```bash
pip install -r requirements.txt
export GITHUB_TOKEN=ghp_xxx          # optional, raises the rate limit
python -m api_sync.cli pallets/flask --db issues.db
# pages=3 fetched=212 inserted=190 updated=0 unchanged=0 skipped_prs=22
python -m api_sync.cli pallets/flask --db issues.db   # second run only fetches changes
sqlite3 issues.db "select number,title,state from issues limit 5"
```

## Tests

```bash
pytest -q --cov=api_sync
```

17 tests, all offline: HTTP is replaced by a fake session, and the rate limiter's clock is
injected, so the suite runs in well under a second. They cover pagination, auth header,
backoff timing, `Retry-After`, giving up, no retry on 4xx, first sync, cursor reuse,
idempotent re-runs, updates, in-run dedupe, schema drift, and crash-resume.

## Design notes and limits

- **Why a cursor plus upsert?** The API's `since` filter is inclusive, so the boundary record
  returns again. Upserts make that harmless instead of needing fragile exact-boundary logic.
- **Why keep `raw` JSON?** If the API adds a field tomorrow, nothing is lost and no migration
  is needed to start using it.
- **Known limits:** deleted issues are not detected (the API does not report deletions);
  single-threaded; one resource type. Natural next steps: comments endpoint, parallel repos,
  Postgres target.
