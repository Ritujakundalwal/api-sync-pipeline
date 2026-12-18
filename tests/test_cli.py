from api_sync import cli
from api_sync.sync import SyncResult


def test_cli_prints_summary(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(cli, "sync_issues", lambda client, store, repo: SyncResult(pages=2, fetched=5, inserted=4, skipped_prs=1))
    cli.main(["o/r", "--db", str(tmp_path / "t.db")])
    assert "pages=2 fetched=5 inserted=4" in capsys.readouterr().out
