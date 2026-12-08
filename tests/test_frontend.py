"""Tests for the browser GUI: static serving and the JavaScript helper tests."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from dlg.app import create_app
from dlg.config import Config

ROOT = Path(__file__).resolve().parent.parent


def test_static_files_served_with_module_safe_mime(tmp_path: Path) -> None:
    """The GUI is served at / and scripts use a JavaScript MIME type.

    Browsers refuse ES module scripts served with a non-JavaScript type.
    """
    client = TestClient(create_app(Config(sessions_dir=tmp_path)))
    index = client.get("/")
    assert index.status_code == 200 and "Declared List Generator" in index.text
    for name in ("app.js", "logic.js"):
        r = client.get(f"/{name}")
        assert r.status_code == 200
        assert "javascript" in r.headers["content-type"]
    assert client.get("/style.css").headers["content-type"].startswith("text/css")
    assert client.get("/api/items").status_code == 200  # API not shadowed by static mount


def test_index_declares_an_icon(tmp_path: Path) -> None:
    """The page declares its own icon so browsers don't request (and 404 on) /favicon.ico."""
    client = TestClient(create_app(Config(sessions_dir=tmp_path)))
    assert 'rel="icon"' in client.get("/").text


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_javascript_logic_unit_tests() -> None:
    """Run the Node built-in test runner over tests/js."""
    result = subprocess.run(
        ["node", "--test", "tests/js"], cwd=ROOT, capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_responses_tell_the_browser_to_revalidate(tmp_path: Path) -> None:
    """GUI files and API answers carry ``Cache-Control: no-cache``.

    Without it browsers kept running an old ``app.js`` after an update until F5.
    """
    client = TestClient(create_app(Config(sessions_dir=tmp_path)))
    for path in ("/", "/app.js", "/logic.js", "/style.css", "/api/info"):
        assert client.get(path).headers["cache-control"] == "no-cache", path


def test_static_files_still_answer_conditional_requests(tmp_path: Path) -> None:
    """Revalidation stays cheap: an unchanged file answers 304."""
    client = TestClient(create_app(Config(sessions_dir=tmp_path)))
    etag = client.get("/app.js").headers["etag"]
    assert client.get("/app.js", headers={"If-None-Match": etag}).status_code == 304


def test_header_has_version_and_file_name_has_reset(tmp_path: Path) -> None:
    """The page has the elements app.js fills/binds for step 1 of 0.3.0."""
    html = TestClient(create_app(Config(sessions_dir=tmp_path))).get("/").text
    assert 'id="version"' in html and 'id="file-name-reset"' in html


def test_open_from_word_is_hidden_until_the_server_offers_it(tmp_path: Path) -> None:
    """The button starts hidden (app.js shows it when /api/info says word); its dialog exists."""
    html = TestClient(create_app(Config(sessions_dir=tmp_path))).get("/").text
    assert 'id="word-open-btn"' in html
    button = html[html.index('id="word-open-btn"'):]
    assert " hidden>" in button[:button.index(">") + 1]
    for element in ("word-dialog", "word-rows", "word-empty", "word-error", "word-refresh", "word-cancel", "word-open"):
        assert f'id="{element}"' in html, element
    js = TestClient(create_app(Config(sessions_dir=tmp_path))).get("/app.js").text
    for element in ("word-open-btn", "word-dialog", "word-rows", "word-open"):
        assert f"$('{element}')" in js, element


def test_mode_picker_and_editor_markup(tmp_path: Path) -> None:
    """The header picker starts hidden (shown when a modes folder is set); editor and Settings row exist."""
    client = TestClient(create_app(Config(sessions_dir=tmp_path)))
    html = client.get("/").text
    box = html[html.index('id="mode-box"'):]
    assert " hidden>" in box[:box.index(">") + 1]
    for element in ("mode-select", "mode-edit-btn", "mode-note", "modes-dir", "modes-browse", "mode-dialog",
                    "mode-pick", "mode-fields", "mode-columns-btn", "mode-inputs", "mode-error", "mode-save",
                    "mode-save-as", "mode-close"):
        assert f'id="{element}"' in html, element
        assert f"$('{element}')" in client.get("/app.js").text, element


def test_layout_editor_markup(tmp_path: Path) -> None:
    """The table layout editor's elements exist and app.js binds them."""
    client = TestClient(create_app(Config(sessions_dir=tmp_path)))
    html, js = client.get("/").text, client.get("/app.js").text
    for element in ("mode-layout-note", "mode-layout-btn", "layout-editor", "le-import", "le-import-file", "le-start",
                    "le-remove", "le-none", "le-columns", "le-add", "le-preview", "le-warnings", "le-error",
                    "le-close", "le-save", "le-merge", "le-split", "le-align", "le-valign", "le-rotation",
                    "le-row-above", "le-row-below", "le-row-remove", "le-row-height", "le-text", "le-header",
                    "le-preview-block"):
        assert f'id="{element}"' in html, element
        assert f"$('{element}')" in js, element


def test_ribbon_tabs_and_status_line_markup(tmp_path: Path) -> None:
    """Three ribbon tabs control their panes (all folded at first); the status line elements exist."""
    client = TestClient(create_app(Config(sessions_dir=tmp_path)))
    html = client.get("/").text
    js = client.get("/app.js").text
    for name in ("session", "mode", "settings"):
        assert f'id="tab-{name}"' in html and f'aria-controls="pane-{name}"' in html, name
        pane = html[html.index(f'id="pane-{name}"'):]
        assert " hidden>" in pane[:pane.index(">") + 1], name
    for element in ("sl-mode", "sl-dirty", "sl-doc", "current", "source", "mode-none"):
        assert f'id="{element}"' in html, element
        assert f"$('{element}')" in js, element
    assert "<details" not in html  # Settings is a ribbon pane now, not a folding panel


def test_settings_pane_is_general_and_setup_is_reached_from_the_mode_pane(tmp_path: Path) -> None:
    """Settings holds folders and warnings only; the Mode pane has the summary and opens the own-setup dialog."""
    client = TestClient(create_app(Config(sessions_dir=tmp_path)))
    html = client.get("/").text
    js = client.get("/app.js").text

    def pane(name: str) -> str:
        start = html.index(f'id="pane-{name}"')
        return html[start:html.index("</section>", start)]

    for element in ("modes-dir", "sessions-dir", "global-sessions-dir", "output-dir", "db-age-days", "settings-save"):
        assert f'id="{element}"' in pane("settings"), element
    start = html.index('id="setup-dialog"')
    setup = html[start:html.index("</dialog>", start)]
    for element in ("items-file", "id-column", "template-file", "layout-file", "layout-sheet", "font-size",
                    "mark-empty", "empty-text", "mode-note", "setup-save", "setup-close"):
        assert f'id="{element}"' in setup, element
        assert f'id="{element}"' not in pane("settings"), element
    for element in ("in-use", "in-use-rows", "setup-btn", "mode-new-btn", "mode-edit-btn"):
        assert f'id="{element}"' in pane("mode"), element
    for element in ("sessions-dir", "sessions-browse", "global-sessions-dir", "global-sessions-browse", "setup-save",
                    "setup-dialog", "setup-btn", "mode-new-btn", "in-use-rows"):
        assert f"$('{element}')" in js, element


def test_session_pane_shows_where_the_session_is_stored(tmp_path: Path) -> None:
    """The Session pane has the "Stored in" line; app.js fills it and offers the mode switch on load."""
    client = TestClient(create_app(Config(sessions_dir=tmp_path)))
    html = client.get("/").text
    start = html.index('id="pane-session"')
    assert 'id="session-path"' in html[start:html.index("</section>", start)]
    js = client.get("/app.js").text
    assert "$('session-path')" in js and "switchModeAction(" in js


def test_help_panel_markup(tmp_path: Path) -> None:
    """The help drawer sits in the table area with its resize grip; app.js binds it and the image viewer."""
    client = TestClient(create_app(Config(sessions_dir=tmp_path)))
    html = client.get("/").text
    area = html[html.index('class="table-area"'):]
    assert area.index('class="table-wrap"') < area.index('id="help-panel"')
    panel = html[html.index('id="help-panel"'):]
    assert " hidden>" in panel[:panel.index(">") + 1]
    js = client.get("/app.js").text
    assert 'id="help-resize"' in panel[:panel.index("</aside>")]
    for element in ("help-panel", "help-resize", "help-title", "help-text", "help-images", "help-close",
                    "image-dialog", "image-full"):
        assert f'id="{element}"' in html and f"$('{element}')" in js, element
