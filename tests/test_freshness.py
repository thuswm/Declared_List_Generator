"""Tests for the item database age check (setting, warning text, API)."""

from __future__ import annotations

import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from dlg.app import create_app
from dlg.config import Config, ConfigError, load_config, save_config
from dlg.freshness import stale_warning

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 11, 29, 12, 0)


def _aged_copy(tmp_path: Path, days: float) -> Path:
    """Copy the example database and set its last-modified time ``days`` ago."""
    path = tmp_path / "items.xlsx"
    shutil.copy(ROOT / "data" / "items.xlsx", path)
    stamp = (datetime.now() - timedelta(days=days)).timestamp()
    os.utime(path, (stamp, stamp))
    return path


def _client(tmp_path: Path, items: Path, max_days: int = 3) -> TestClient:
    """A client on ``items`` with the given age limit (no config file)."""
    cfg = Config(items_file=items, template_file=ROOT / "templates" / "declared_list_template.docx",
                 sessions_dir=tmp_path / "s", output_dir=tmp_path / "out", max_database_age_days=max_days)
    return TestClient(create_app(cfg), client=("127.0.0.1", 50000))  # settings and headers are local-only


@pytest.mark.parametrize("age, expected", [
    (timedelta(days=2, hours=23), ""),
    (timedelta(days=3), ""),  # exactly at the limit is still fine
    (timedelta(days=3, minutes=1), "3 days ago"),
    (timedelta(days=10, hours=5), "10 days ago"),
])
def test_stale_warning_limit(age: timedelta, expected: str) -> None:
    """Older than the limit warns, with whole days and the file's date."""
    warning = stale_warning(NOW - age, 3, now=NOW)
    if not expected:
        assert warning == ""
    else:
        assert expected in warning and (NOW - age).strftime("%Y-%m-%d %H:%M") in warning
        assert "limit 3 days" in warning


def test_stale_warning_off_or_unknown() -> None:
    """Limit 0 turns the check off; an unknown date never warns; singular wording."""
    assert stale_warning(NOW - timedelta(days=400), 0, now=NOW) == ""
    assert stale_warning(None, 3, now=NOW) == ""
    assert "1 day ago (limit 1 day)" in stale_warning(NOW - timedelta(days=1, hours=1), 1, now=NOW)


def test_config_default_roundtrip_and_validation(tmp_path: Path) -> None:
    """Default 3 days, saved and loaded; negative or non-integer values are refused."""
    path = tmp_path / "config.toml"
    assert load_config(path).max_database_age_days == 3
    save_config(Config(max_database_age_days=7), path)
    assert load_config(path).max_database_age_days == 7
    for bad in ("-1", "2.5", '"3"', "true"):
        path.write_text(f"max_database_age_days = {bad}\n")
        with pytest.raises(ConfigError, match="Database age"):
            load_config(path)


def test_items_and_export_report_an_old_database(tmp_path: Path) -> None:
    """GET /api/items and the export carry the date and the warning; export still works."""
    client = _client(tmp_path, _aged_copy(tmp_path, 5))
    body = client.get("/api/items").json()
    assert body["database_modified"]
    assert "5 days ago" in body["database_warning"]
    r = client.post("/api/export", json={"selected_ids": ["DL-001"], "file_name": "x"})
    assert r.status_code == 200
    assert "5 days ago" in r.json()["database_warning"]


def test_recent_database_or_check_off_gives_no_warning(tmp_path: Path) -> None:
    """A fresh file, or limit 0, gives no warning (the date is still reported)."""
    fresh = _client(tmp_path, _aged_copy(tmp_path, 1)).get("/api/items").json()
    assert fresh["database_warning"] == "" and fresh["database_modified"]
    off = _client(tmp_path, _aged_copy(tmp_path, 50), max_days=0).get("/api/items").json()
    assert off["database_warning"] == ""


def test_settings_change_the_limit(tmp_path: Path) -> None:
    """PUT /api/settings validates and applies the limit at once."""
    client = _client(tmp_path, _aged_copy(tmp_path, 5))
    assert client.put("/api/settings", json={"max_database_age_days": -1}).status_code == 400
    assert client.put("/api/settings", json={"max_database_age_days": 7}).json()["max_database_age_days"] == 7
    assert client.get("/api/items").json()["database_warning"] == ""


def test_headers_report_the_file_date(tmp_path: Path) -> None:
    """The ID column pick list request also returns the database file's date, for Settings."""
    items = _aged_copy(tmp_path, 2)
    body = _client(tmp_path, items).get("/api/headers", params={"items_file": str(items)}).json()
    expected = datetime.fromtimestamp(items.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    assert body["modified"] == expected
