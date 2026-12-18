from api_sync.client import ApiClient
from api_sync.ratelimit import TokenBucket
from api_sync.store import Store
from api_sync.sync import sync_issues
from tests.fakes import FakeResp, FakeSession, NO_SLEEP, issue

NEXT = {"Link": '<https://api.github.com/p2>; rel="next"'}


def client(responses):
    s = FakeSession(responses)
    return ApiClient(session=s, limiter=TokenBucket(1000, 1000), sleep=NO_SLEEP), s


def test_first_sync_inserts_and_skips_pull_requests():
    c, _ = client([FakeResp(body=[issue(1, "2026-02-01T00:00:00Z"),
                                  issue(2, "2026-02-02T00:00:00Z", pull_request={"url": "x"})],
                            headers=NEXT),
                   FakeResp(body=[issue(3, "2026-02-03T00:00:00Z")])])
    st = Store(); r = sync_issues(c, st, "o/r")
    assert (r.pages, r.fetched, r.inserted, r.skipped_prs) == (2, 3, 2, 1)
    assert st.count() == 2


def test_cursor_saved_and_used_as_since_on_next_run():
    st = Store()
    c1, _ = client([FakeResp(body=[issue(1, "2026-02-01T00:00:00Z"), issue(2, "2026-02-05T00:00:00Z")])])
    sync_issues(c1, st, "o/r")
    assert st.get_cursor("issues:o/r") == "2026-02-05T00:00:00Z"
    c2, s2 = client([FakeResp(body=[])])
    sync_issues(c2, st, "o/r")
    assert s2.calls[0][1]["since"] == "2026-02-05T00:00:00Z"


def test_rerun_is_idempotent_no_duplicates():
    st = Store(); data = [issue(1, "2026-02-01T00:00:00Z")]
    sync_issues(client([FakeResp(body=data)])[0], st, "o/r")
    r = sync_issues(client([FakeResp(body=data)])[0], st, "o/r")   # same record again (inclusive 'since')
    assert st.count() == 1 and r.unchanged == 1 and r.inserted == 0


def test_changed_record_is_updated_not_duplicated():
    st = Store()
    sync_issues(client([FakeResp(body=[issue(1, "2026-02-01T00:00:00Z")])])[0], st, "o/r")
    r = sync_issues(client([FakeResp(body=[issue(1, "2026-03-01T00:00:00Z", title="Renamed")])])[0], st, "o/r")
    assert r.updated == 1 and st.count() == 1
    assert st.db.execute("SELECT title FROM issues").fetchone()[0] == "Renamed"


def test_duplicate_ids_within_one_run_are_deduped():
    r = sync_issues(client([FakeResp(body=[issue(1, "2026-02-01T00:00:00Z"),
                                           issue(1, "2026-02-01T00:00:00Z")])])[0], Store(), "o/r")
    assert r.inserted == 1


def test_schema_drift_missing_fields_do_not_crash_and_raw_is_kept():
    st = Store()
    sync_issues(client([FakeResp(body=[{"id": 9, "updated_at": "2026-02-01T00:00:00Z",
                                        "brand_new_field": "keep me"}])])[0], st, "o/r")
    title, raw = st.db.execute("SELECT title, raw FROM issues WHERE id=9").fetchone()
    assert title is None and "brand_new_field" in raw


def test_checkpoint_survives_a_crash_mid_sync():
    st = Store()
    c, _ = client([FakeResp(body=[issue(1, "2026-02-01T00:00:00Z")], headers=NEXT), FakeResp(500)] * 1
                  + [FakeResp(500)] * 5)
    try:
        sync_issues(c, st, "o/r")
    except Exception:
        pass
    assert st.count() == 1 and st.get_cursor("issues:o/r") == "2026-02-01T00:00:00Z"
