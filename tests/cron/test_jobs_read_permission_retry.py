"""jobs.json reads must survive a transient Windows share violation.

A concurrent atomic replace (or an antivirus scan) can hold ``jobs.json`` for a
few milliseconds; a single ``open()`` then raises ``PermissionError`` and the
whole cron tick is skipped (2026-12-15: two PR-watch rounds lost this way).
``load_jobs()`` retries briefly before surfacing the failure.
"""

import pytest

from cron import jobs


@pytest.fixture()
def cron_store(tmp_path, monkeypatch):
    """Route the cron store to an isolated temp dir."""
    cron_dir = tmp_path / "cron"
    monkeypatch.setattr(jobs, "CRON_DIR", cron_dir)
    monkeypatch.setattr(jobs, "JOBS_FILE", cron_dir / "jobs.json")
    monkeypatch.setattr(jobs, "OUTPUT_DIR", cron_dir / "output")
    return cron_dir


def test_retries_transient_permission_error(cron_store, monkeypatch):
    jobs.save_jobs([{"id": "seed", "prompt": "hello"}])
    real = jobs._parse_jobs_file
    calls = {"n": 0}

    def flaky(path):
        calls["n"] += 1
        if calls["n"] <= 2:
            raise PermissionError(13, "Permission denied", str(path))
        return real(path)

    monkeypatch.setattr(jobs, "_parse_jobs_file", flaky)
    monkeypatch.setattr(jobs, "_JOBS_READ_BACKOFF_SECONDS", 0.0)

    loaded = jobs.load_jobs()

    assert calls["n"] >= 3, "a transient PermissionError must be retried, not surfaced"
    assert loaded[0]["id"] == "seed"


def test_gives_up_after_max_attempts(cron_store, monkeypatch):
    jobs.save_jobs([{"id": "seed", "prompt": "hello"}])

    def always_denied(path):
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(jobs, "_parse_jobs_file", always_denied)
    monkeypatch.setattr(jobs, "_JOBS_READ_BACKOFF_SECONDS", 0.0)

    with pytest.raises(RuntimeError, match="Failed to read cron database"):
        jobs.load_jobs()
