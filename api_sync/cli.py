"""Command line: python -m api_sync.cli owner/repo [--db issues.db]"""
import argparse
import os

from .client import ApiClient
from .store import Store
from .sync import sync_issues


def main(argv=None):
    ap = argparse.ArgumentParser(description="Sync GitHub issues into SQLite (incremental).")
    ap.add_argument("repo", help="owner/name, e.g. pallets/flask")
    ap.add_argument("--db", default="issues.db")
    a = ap.parse_args(argv)
    r = sync_issues(ApiClient(token=os.environ.get("GITHUB_TOKEN")), Store(a.db), a.repo)
    print(f"pages={r.pages} fetched={r.fetched} inserted={r.inserted} "
          f"updated={r.updated} unchanged={r.unchanged} skipped_prs={r.skipped_prs}")


if __name__ == "__main__":
    main()
