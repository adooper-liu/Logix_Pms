"""Write-capable frontend verification must target isolated SQLite."""

import pytest

from scripts.verification_target import validate_write_target


def test_write_target_accepts_only_sqlite_health():
    validate_write_target("http://127.0.0.1:9000", {"database": "sqlite", "database_ok": True})


def test_write_target_rejects_postgres_health_before_browser_actions():
    with pytest.raises(RuntimeError, match="SQLite"):
        validate_write_target(
            "http://127.0.0.1:8123", {"database": "postgresql", "database_ok": True}
        )


def test_write_target_rejects_missing_health_proof():
    with pytest.raises(RuntimeError, match="health"):
        validate_write_target("http://127.0.0.1:8123", {})
