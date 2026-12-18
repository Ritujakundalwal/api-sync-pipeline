"""SQLite storage: idempotent upserts plus a saved cursor for incremental sync."""
import json
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS issues (
  id INTEGER PRIMARY KEY, number INTEGER, title TEXT, state TEXT, author TEXT,
  labels TEXT, created_at TEXT, updated_at TEXT, raw TEXT
);
CREATE TABLE IF NOT EXISTS sync_state (key TEXT PRIMARY KEY, value TEXT);
"""


class Store:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)

    def get_cursor(self, key):
        row = self.db.execute("SELECT value FROM sync_state WHERE key=?", (key,)).fetchone()
        return row[0] if row else None

    def set_cursor(self, key, value):
        self.db.execute(
            "INSERT INTO sync_state(key,value) VALUES(?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
        self.db.commit()

    def upsert_issue(self, rec):
        """Insert or update one record. Returns 'inserted', 'updated' or 'unchanged'.

        Fields are read with .get() so a missing/renamed field in the API response
        never crashes the sync; the full payload is kept in `raw` so new fields are not lost.
        """
        existing = self.db.execute(
            "SELECT updated_at FROM issues WHERE id=?", (rec["id"],)).fetchone()
        labels = json.dumps([l.get("name") for l in rec.get("labels", []) if isinstance(l, dict)])
        row = (rec["id"], rec.get("number"), rec.get("title"), rec.get("state"),
               (rec.get("user") or {}).get("login"), labels,
               rec.get("created_at"), rec.get("updated_at"), json.dumps(rec, sort_keys=True))
        self.db.execute(
            "INSERT INTO issues VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
            "number=excluded.number,title=excluded.title,state=excluded.state,"
            "author=excluded.author,labels=excluded.labels,created_at=excluded.created_at,"
            "updated_at=excluded.updated_at,raw=excluded.raw", row)
        if existing is None:
            return "inserted"
        return "unchanged" if existing[0] == rec.get("updated_at") else "updated"

    def commit(self):
        self.db.commit()

    def count(self):
        return self.db.execute("SELECT COUNT(*) FROM issues").fetchone()[0]
