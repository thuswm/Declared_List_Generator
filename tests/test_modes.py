"""Tests for mode files (``dlg.modes``), their settings in ``config.toml`` and their use by the API."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from dlg.app import create_app
from dlg.config import Config, load_config
from dlg.modes import (
    MODE_KIND, InputSpec, Mode, ModeError, apply_mode, copy_help_image, effective_settings, list_modes, load_mode,
    mode_name_problem, mode_path, move_into_folder, rename_mode, save_mode,
)

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ("127.0.0.1", 50000)


def _write(path: Path, data: object) -> Path:
    """Write JSON (or raw text) to a file, creating its folder."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return path


def _mode(**fields: object) -> dict:
    """A minimal mode file's contents."""
    return {"kind": MODE_KIND, "schema_version": 1, **fields}


# ---- reading and writing --------------------------------------------------

def test_round_trip(tmp_path: Path) -> None:
    """What is saved is read back the same; the file is readable JSON with kind and version."""
    mode = Mode(description="Rig lists", items_file="db/items.xlsx", id_column="TC ID",
                inputs={"Checked by": InputSpec(options=["Ann", "Bob"], only_options=True, default="Ann")})
    path = tmp_path / "modes" / "Rig.json"
    save_mode(mode, path)
    assert load_mode(path).model_dump(exclude={"schema_version"}) == mode.model_dump(exclude={"schema_version"})
    data = json.loads(path.read_text(encoding="utf-8"))
    # Without a layout: version 1 and no "layout" key, so DLG 0.9.0 can still read it.
    assert (data["kind"], data["schema_version"]) == (MODE_KIND, 1) and "layout" not in data
    assert list(tmp_path.joinpath("modes").iterdir()) == [path]  # no temporary file left


def test_unknown_fields_are_ignored_and_text_stripped(tmp_path: Path) -> None:
    """A file from a newer minor change still loads; stray spaces do not make a field 'set'."""
    path = _write(tmp_path / "m.json", _mode(items_file="  ", id_column=" ID ", future_field=1))
    mode = load_mode(path)
    assert (mode.items_file, mode.id_column) == ("", "ID")


@pytest.mark.parametrize("content, fragment", [
    ("{not json", "not valid JSON"),
    ({"schema_version": 1}, "not a DLG mode file"),
    ({"kind": MODE_KIND, "schema_version": 3}, "made by a newer DLG"),
    (_mode(inputs={"Lot": {"options": [], "only_options": True}}), "needs at least one option"),
    (_mode(inputs={"Lot": {"options": ["A"], "only_options": True, "default": "B"}}), "'B' is not one of"),
    (_mode(inputs={"Lot": {}, "Lot*": {}}), "listed twice"),
    (_mode(inputs={" * ": {}}), "has no name"),
    (_mode(id_column=5), "id_column"),
])
def test_invalid_mode_files(tmp_path: Path, content: object, fragment: str) -> None:
    """Each problem gives a ModeError naming it."""
    path = _write(tmp_path / "m.json", content)
    with pytest.raises(ModeError, match=fragment):
        load_mode(path)


def test_missing_mode_file(tmp_path: Path) -> None:
    """A clear message with the path."""
    with pytest.raises(ModeError, match="not found"):
        load_mode(tmp_path / "gone.json")


def test_input_options_are_cleaned() -> None:
    """Stripped, empty and repeated options dropped; the '*' of a layout name removed."""
    mode = Mode(inputs={"Lot *": InputSpec(options=[" A ", "", "B", "A"], default=" free text ")})
    assert mode.inputs == {"Lot": InputSpec(options=["A", "B"], default="free text")}


@pytest.mark.parametrize("name, ok", [
    ("Rig tests", True), ("Prüfstand 7", True), ("", False), ("a/b", False), ("x:y", False),
    ("CON", False), ("ends.", False), ("x" * 101, False),
])
def test_mode_names_are_file_names(name: str, ok: bool) -> None:
    """The name becomes the file name, so Windows' rules apply on every platform."""
    assert (mode_name_problem(name) is None) == ok


def test_mode_path(tmp_path: Path) -> None:
    """<folder>/<name>/mode.json; an old single file while there is no folder; a bad name is refused."""
    assert mode_path(tmp_path, " Rig ") == tmp_path / "Rig" / "mode.json"  # new: a folder
    _write(tmp_path / "Rig.json", _mode())
    assert mode_path(tmp_path, "Rig") == tmp_path / "Rig.json"
    _write(tmp_path / "Rig" / "mode.json", _mode())
    assert mode_path(tmp_path, "Rig") == tmp_path / "Rig" / "mode.json"  # the folder wins
    with pytest.raises(ModeError):
        mode_path(tmp_path, "../x")


def test_list_modes(tmp_path: Path) -> None:
    """Sorted by name (any case); broken files listed with their error; temp files and others skipped."""
    folder = tmp_path / "modes"
    _write(folder / "beta.json", _mode(description="B"))
    _write(folder / "Alpha.json", _mode(description="A"))
    _write(folder / "broken.json", "{")
    _write(folder / "~beta.tmp", "x")
    _write(folder / "notes.txt", "x")
    _write(folder / "Gamma" / "mode.json", _mode(description="G"))
    _write(folder / "beta" / "mode.json", _mode(description="B in folder"))  # wins over beta.json
    (folder / "help").mkdir()  # a folder without mode.json is not a mode
    entries = list_modes(folder)
    assert [(e.name, e.description, bool(e.error), e.in_folder) for e in entries] == [
        ("Alpha", "A", False, False), ("beta", "B in folder", False, True), ("broken", "", True, False),
        ("Gamma", "G", False, True)]
    assert list_modes(None) == [] and list_modes(tmp_path / "missing") == []


# ---- applying a mode ------------------------------------------------------

def test_apply_mode_resolves_relative_paths_against_the_mode_folder(tmp_path: Path) -> None:
    """Set fields win, relative to the mode file's folder; empty ones keep the personal value."""
    personal = Config(items_file=tmp_path / "mine.xlsx", id_column="ID", table_layout_file=tmp_path / "my layout.xlsx",
                      sessions_dir=tmp_path / "my sessions", table_layout_sheet="Word layout")
    folder = tmp_path / "share" / "modes"
    mode = Mode(items_file="../data/rig.xlsx", id_column="TC ID", template_file=str(tmp_path / "t.docx"))
    result = apply_mode(personal, mode, folder)
    assert result.items_file == tmp_path / "share" / "data" / "rig.xlsx"  # ".." resolved
    assert result.template_file == tmp_path / "t.docx"
    assert result.id_column == "TC ID"
    assert result.sessions_dir == tmp_path / "my sessions"
    assert result.table_layout_sheet == "Word layout"
    # The mode's database brings its own layout sheet, not the personal layout file.
    assert result.table_layout_file is None
    assert personal.items_file == tmp_path / "mine.xlsx"  # not changed


def test_apply_mode_layout_file(tmp_path: Path) -> None:
    """A mode layout file is used with the personal database too."""
    personal = Config(items_file=tmp_path / "mine.xlsx")
    result = apply_mode(personal, Mode(table_layout_file="layout.xlsx", table_layout_sheet="L"), tmp_path)
    assert (result.items_file, result.table_layout_file, result.table_layout_sheet) == (
        tmp_path / "mine.xlsx", tmp_path / "layout.xlsx", "L")


def test_effective_settings(tmp_path: Path) -> None:
    """No mode → personal; a usable mode → applied; problems → personal plus a warning."""
    folder = tmp_path / "modes"
    _write(folder / "Rig.json", _mode(id_column="TC ID"))
    _write(folder / "Bad.json", "{")
    personal = Config(id_column="ID", modes_dir=folder)

    assert effective_settings(personal).config is personal
    rig = effective_settings(Config(id_column="ID", modes_dir=folder, active_mode="Rig"))
    assert (rig.mode_name, rig.config.id_column, rig.warning) == ("Rig", "TC ID", "")
    for name, fragment in (("Bad", "not valid JSON"), ("Gone", "not found")):
        result = effective_settings(Config(id_column="ID", modes_dir=folder, active_mode=name))
        assert result.mode_name == "" and result.config.id_column == "ID"
        assert fragment in result.warning and "Your own settings are used" in result.warning
    no_folder = effective_settings(Config(active_mode="Rig"))
    assert "no modes folder is set" in no_folder.warning


# ---- config.toml ----------------------------------------------------------

def test_config_mode_settings(tmp_path: Path) -> None:
    """modes_dir is an optional path (relative to config.toml); active_mode a stripped name."""
    path = tmp_path / "config.toml"
    path.write_text('modes_dir = "shared/modes"\nactive_mode = " Rig "\n', encoding="utf-8")
    cfg = load_config(path)
    assert (cfg.modes_dir, cfg.active_mode) == (tmp_path / "shared/modes", "Rig")
    path.write_text('modes_dir = ""\n', encoding="utf-8")
    assert load_config(path).modes_dir is None


def test_old_config_gets_mode_settings_appended(tmp_path: Path) -> None:
    """An older config.toml gets the new keys, unset: DLG works as before."""
    path = tmp_path / "config.toml"
    path.write_text('id_column = "ID"\n', encoding="utf-8")
    cfg = load_config(path)
    assert (cfg.modes_dir, cfg.active_mode) == (None, "")
    text = path.read_text(encoding="utf-8")
    assert 'modes_dir = ""' in text and 'active_mode = ""' in text


# ---- the API uses the mode ---------------------------------------------------

def _client(tmp_path: Path, active_mode: str) -> TestClient:
    """Personal settings: the example database; a mode 'Other' with a copy renamed and another ID column."""
    data = tmp_path / "share" / "data"
    data.mkdir(parents=True)
    shutil.copy(ROOT / "data" / "items.xlsx", data / "rig items.xlsx")
    modes = tmp_path / "share" / "modes"
    _write(modes / "Other.json", _mode(items_file="../data/rig items.xlsx", sessions_dir="../sessions"))
    cfg = Config(items_file=ROOT / "data" / "items.xlsx", template_file=ROOT / "templates" / "declared_list_template.docx",
                 sessions_dir=tmp_path / "mine", output_dir=tmp_path / "out", max_database_age_days=0,
                 table_layout_file=ROOT / "data" / "layout_example.xlsx",
                 modes_dir=modes, active_mode=active_mode)
    return TestClient(create_app(cfg), client=LOCAL)


def test_api_without_mode_uses_personal_settings(tmp_path: Path) -> None:
    """Nothing changes when no mode is selected."""
    body = _client(tmp_path, "").get("/api/items").json()
    assert (body["source"], body["mode"], body["mode_warning"]) == ("items.xlsx", "", "")
    assert body["layout"] == "layout_example.xlsx › Word layout"


def test_api_uses_the_active_mode(tmp_path: Path) -> None:
    """The mode's database (with its own layout sheet, if any) and session folder are used."""
    client = _client(tmp_path, "Other")
    body = client.get("/api/items").json()
    assert (body["source"], body["mode"]) == ("rig items.xlsx", "Other")
    # Not the personal layout file: the mode's database has no layout sheet, so the automatic table.
    assert body["layout"] == ""
    r = client.post("/api/sessions", json={"name": "S1", "selected_ids": ["DL-001"]})
    assert r.status_code in (200, 201), r.text
    assert (tmp_path / "share" / "sessions").is_dir() and not (tmp_path / "mine").exists()
    # The Settings panel still shows (and saves) the personal settings.
    assert client.get("/api/settings").json()["items_file"] == str(ROOT / "data" / "items.xlsx")


def test_api_with_a_broken_mode_falls_back(tmp_path: Path) -> None:
    """A missing mode does not stop DLG: personal settings plus a warning."""
    body = _client(tmp_path, "Gone").get("/api/items").json()
    assert body["source"] == "items.xlsx" and body["mode"] == ""
    assert "Mode 'Gone' cannot be used" in body["mode_warning"]


# ---- step 3: switching, editing, sessions ------------------------------------

def test_api_modes_list_and_switch(tmp_path: Path) -> None:
    """GET lists the modes; PUT active switches (and is saved); broken modes are refused."""
    client = _client(tmp_path, "")
    modes = tmp_path / "share" / "modes"
    _write(modes / "Broken.json", "{")
    state = client.get("/api/modes").json()
    assert (state["modes_dir"], state["selected"], state["active"]) == (str(modes), "", "")
    assert [(m["name"], bool(m["error"])) for m in state["modes"]] == [("Broken", True), ("Other", False)]
    assert state["sessions_dir"] == str(tmp_path / "mine")

    state = client.put("/api/modes/active", json={"name": "Other"}).json()
    assert (state["selected"], state["active"], state["warning"]) == ("Other", "Other", "")
    # The mode sets the database (so the layout too) and My sessions.
    assert state["overrides"] == ["items_file", "sessions_dir", "table_layout_file"]
    assert state["sessions_dir"] == str(tmp_path / "share" / "sessions")
    assert client.get("/api/items").json()["source"] == "rig items.xlsx"

    r = client.put("/api/modes/active", json={"name": "Broken"})
    assert r.status_code == 400 and "not valid JSON" in r.json()["detail"]
    assert client.get("/api/modes").json()["active"] == "Other"  # unchanged
    assert client.put("/api/modes/active", json={"name": "../x"}).status_code == 400
    assert client.put("/api/modes/active", json={"name": ""}).json()["active"] == ""


def test_api_switch_is_saved_in_config_toml(tmp_path: Path) -> None:
    """The choice survives a restart."""
    path = tmp_path / "config.toml"
    modes = tmp_path / "modes"
    _write(modes / "Rig.json", _mode())
    cfg = load_config(path)
    cfg.modes_dir = modes
    client = TestClient(create_app(cfg, config_path=path), client=LOCAL)
    assert client.put("/api/modes/active", json={"name": "Rig"}).status_code == 200
    assert load_config(path).active_mode == "Rig"


def test_api_modes_without_folder(tmp_path: Path) -> None:
    """No modes folder: an empty list, and editing asks for the folder."""
    client = TestClient(create_app(Config(sessions_dir=tmp_path / "s")), client=LOCAL)
    state = client.get("/api/modes").json()
    assert (state["modes_dir"], state["modes"]) == ("", [])
    r = client.put("/api/modes/file", json={"name": "X", "mode": {}})
    assert r.status_code == 400 and "modes folder" in r.json()["detail"]


def test_api_mode_editor_round_trip(tmp_path: Path) -> None:
    """Save a new mode, read it back, refuse a second save under the same name unless overwriting."""
    client = _client(tmp_path, "")
    body = {"name": "New one", "mode": {"description": "D", "id_column": "ID",
                                        "inputs": {"Checked by": {"options": ["Ann", "Bob"], "only_options": True}}}}
    r = client.put("/api/modes/file", json=body)
    assert r.status_code == 200, r.text
    assert r.json()["path"] == str(tmp_path / "share" / "modes" / "New one" / "mode.json")
    assert r.json()["in_folder"] and r.json()["folder"] == str(tmp_path / "share" / "modes" / "New one")
    got = client.get("/api/modes/file", params={"name": "New one"}).json()
    assert got["mode"]["description"] == "D"
    assert got["mode"]["inputs"]["Checked by"] == {"options": ["Ann", "Bob"], "only_options": True, "default": "",
                                                   "help": "", "help_images": []}
    assert "kind" not in got["mode"]
    assert client.put("/api/modes/file", json=body).status_code == 409
    assert client.put("/api/modes/file", json={**body, "overwrite": True}).status_code == 200
    assert client.get("/api/modes/file", params={"name": "Gone"}).status_code == 404


def test_api_mode_editor_reports_invalid_input(tmp_path: Path) -> None:
    """A readable 400, naming the field."""
    client = _client(tmp_path, "")
    r = client.put("/api/modes/file", json={"name": "X", "mode": {
        "inputs": {"Lot": {"options": ["A"], "only_options": True, "default": "B"}}}})
    assert r.status_code == 400
    assert r.json()["detail"] == "Mode 'X' is invalid: inputs.Lot: the default 'B' is not one of the options"
    assert client.put("/api/modes/file", json={"name": "a:b", "mode": {}}).status_code == 400


def test_api_mode_columns(tmp_path: Path) -> None:
    """The editor learns the input columns of the mode's database and layout (as edited, unsaved)."""
    client = _client(tmp_path, "")
    layout = {"table_layout_file": str(ROOT / "data" / "layout_example.xlsx")}
    r = client.post("/api/modes/columns", json={"mode": layout})
    assert r.status_code == 200, r.text
    assert r.json()["input_columns"] == ["Serial number", "Checked by"]
    assert r.json()["source"] == "items.xlsx · layout_example.xlsx › Word layout"
    # Relative paths: against the modes folder, as when saved.
    r = client.post("/api/modes/columns", json={"mode": {"items_file": "../data/rig items.xlsx"}})
    assert r.status_code == 200 and r.json()["source"] == "rig items.xlsx · automatic table"
    r = client.post("/api/modes/columns", json={"mode": {"items_file": "missing.xlsx"}})
    assert r.status_code == 500 and "missing.xlsx" in r.json()["detail"]


def test_sessions_record_the_mode(tmp_path: Path) -> None:
    """Saved sessions carry the active mode's name ('' without a mode)."""
    client = _client(tmp_path, "")
    assert client.post("/api/sessions", json={"name": "Plain", "selected_ids": []}).json()["mode"] == ""
    client.put("/api/modes/active", json={"name": "Other"})
    saved = client.post("/api/sessions", json={"name": "Rig", "selected_ids": ["DL-001"]}).json()
    assert saved["mode"] == "Other"
    assert client.get("/api/sessions/Rig").json()["mode"] == "Other"


def test_settings_modes_dir(tmp_path: Path) -> None:
    """Settings show and change the modes folder; a missing folder is refused; '' unsets it."""
    client = _client(tmp_path, "")
    modes = str(tmp_path / "share" / "modes")
    assert client.get("/api/settings").json()["modes_dir"] == modes
    assert client.put("/api/settings", json={"modes_dir": str(tmp_path / "nope")}).status_code == 400
    assert client.put("/api/settings", json={"modes_dir": ""}).json()["modes_dir"] == ""
    assert client.put("/api/settings", json={"modes_dir": modes}).json()["modes_dir"] == modes


# ---- step 4: options and defaults for input columns -------------------------

def test_api_items_carry_the_modes_input_options(tmp_path: Path) -> None:
    """Only input columns of the table get options; without a mode there are none."""
    client = _client(tmp_path, "")
    assert client.get("/api/items").json()["input_options"] == {}
    _write(tmp_path / "share" / "modes" / "Inputs.json", _mode(inputs={
        "Checked by": {"options": ["Ann", "Bob"], "only_options": True, "default": "Ann"},
        "Serial number": {"options": ["SN-1"]},
        "Name": {"options": ["not an input column"]},
        "Gone": {"options": ["x"]},
    }))
    client.put("/api/modes/active", json={"name": "Inputs"})
    options = client.get("/api/items").json()["input_options"]
    assert options == {
        "Checked by": {"options": ["Ann", "Bob"], "only_options": True, "default": "Ann", "help": "", "help_images": []},
        "Serial number": {"options": ["SN-1"], "only_options": False, "default": "", "help": "", "help_images": []},
    }


def test_example_mode_file_works(tmp_path: Path) -> None:
    """The shipped example mode loads, resolves to the example files, and its inputs reach the GUI."""
    cfg = Config(sessions_dir=tmp_path / "s", output_dir=tmp_path / "out", max_database_age_days=0,
                 modes_dir=ROOT / "modes", active_mode="Example")
    settings = effective_settings(cfg)
    assert settings.warning == ""
    assert settings.config.items_file.resolve() == (ROOT / "data" / "items.xlsx").resolve()
    assert settings.config.table_layout_file is None and settings.mode.layout is not None  # its own layout
    body = TestClient(create_app(cfg), client=LOCAL).get("/api/items").json()
    assert body["mode"] == "Example" and body["layout"] == "mode 'Example'"
    assert body["word_columns"][1] == "Name + Description"
    assert body["input_options"]["Checked by"]["default"] == "Ann"
    assert set(body["input_options"]) == {"Checked by", "Serial number"}


# ---- 0.11.0: a mode sets font size and empty-cell text --------------------------

def test_format_fields_are_optional_and_left_out_when_unset(tmp_path: Path) -> None:
    """Unset format fields are not written (the file stays readable as before); set ones round-trip."""
    path = tmp_path / "M.json"
    save_mode(Mode(description="d"), path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert not {"table_font_size", "mark_empty_inputs", "empty_input_text"} & data.keys()
    assert data["schema_version"] == 1
    save_mode(Mode(table_font_size=0, mark_empty_inputs=False, empty_input_text=" n/a "), path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert (data["table_font_size"], data["mark_empty_inputs"], data["empty_input_text"]) == (0, False, "n/a")
    loaded = load_mode(path)
    assert (loaded.table_font_size, loaded.mark_empty_inputs, loaded.empty_input_text) == (0, False, "n/a")


@pytest.mark.parametrize(("fields", "fragment"), [
    ({"table_font_size": 7.3}, "steps of 0.5"),
    ({"table_font_size": 100}, "Table font size"),
    ({"empty_input_text": "x" * 101}, "at most 100"),
])
def test_format_fields_are_validated(tmp_path: Path, fields: dict, fragment: str) -> None:
    """The same rules as the personal settings."""
    with pytest.raises(ModeError, match=fragment):
        load_mode(_write(tmp_path / "M.json", _mode(**fields)))


def test_apply_mode_format_fields(tmp_path: Path) -> None:
    """Set fields replace the personal ones (0 and False included); unset ones keep them."""
    personal = Config(table_font_size=9, mark_empty_inputs=True, empty_input_text="TBD")
    kept = apply_mode(personal, Mode(), tmp_path)
    assert (kept.table_font_size, kept.mark_empty_inputs, kept.empty_input_text) == (9, True, "TBD")
    now = apply_mode(personal, Mode(table_font_size=0, mark_empty_inputs=False, empty_input_text="n/a"), tmp_path)
    assert (now.table_font_size, now.mark_empty_inputs, now.empty_input_text) == (0, False, "n/a")
    assert Mode(mark_empty_inputs=False, empty_input_text="n/a").sets() == ["mark_empty_inputs", "empty_input_text"]


def test_api_modes_report_what_is_in_use(tmp_path: Path) -> None:
    """GET /api/modes: overrides name the format fields; in_use has the effective setup."""
    client = _client(tmp_path, "Other")
    modes = tmp_path / "share" / "modes"
    _write(modes / "Other.json", _mode(items_file="../data/rig items.xlsx", mark_empty_inputs=True,
                                       empty_input_text="open"))
    body = client.get("/api/modes").json()
    assert {"items_file", "table_layout_file", "mark_empty_inputs", "empty_input_text"} <= set(body["overrides"])
    assert "table_font_size" not in body["overrides"]
    in_use = body["in_use"]
    assert in_use["items_file"].endswith("rig items.xlsx") and in_use["table_layout_file"] == ""
    assert (in_use["mark_empty_inputs"], in_use["empty_input_text"], in_use["table_font_size"]) == (True, "open", 0)


def test_export_uses_the_modes_empty_cell_text(tmp_path: Path) -> None:
    """The export writes the mode's text into empty input cells, not the personal setting (off)."""
    from docx import Document

    client = _client(tmp_path, "Other")
    modes = tmp_path / "share" / "modes"
    _write(modes / "Other.json", _mode(mark_empty_inputs=True, empty_input_text="open"))
    r = client.post("/api/export", json={"selected_ids": ["DL-001"], "file_name": "x", "overwrite": True})
    assert r.status_code == 200, r.text
    assert r.json()["empty_input_text"] == "open"
    cells = [c.text for row in Document(r.json()["path"]).tables[-1].rows for c in row.cells]
    assert "open" in cells


# ---- 0.12.0: help for input columns -----------------------------------------------

def test_input_help_is_cleaned_and_left_out_when_empty(tmp_path: Path) -> None:
    """Help text is stripped, images deduplicated; empty help is not written, so files stay as before."""
    spec = InputSpec(help="  R: G = one\nL = two  ", help_images=[" help/a.png ", "help/a.png", "", "b.SVG"])
    assert spec.help == "R: G = one\nL = two" and spec.help_images == ["help/a.png", "b.SVG"]
    path = tmp_path / "M.json"
    save_mode(Mode(inputs={"Lot": InputSpec(options=["1"]), "Code": spec}), path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["inputs"]["Lot"] == {"options": ["1"], "only_options": False, "default": ""}
    assert data["inputs"]["Code"]["help_images"] == ["help/a.png", "b.SVG"]
    assert load_mode(path).inputs["Code"] == spec


@pytest.mark.parametrize(("spec", "fragment"), [
    ({"help_images": ["notes.txt"]}, "not an image file"),
    ({"help_images": ["x.exe"]}, "not an image file"),
    ({"help": "x" * 5001}, "at most 5000"),
])
def test_input_help_is_validated(tmp_path: Path, spec: dict, fragment: str) -> None:
    """Only image files; help text has a limit."""
    with pytest.raises(ModeError, match=fragment):
        load_mode(_write(tmp_path / "M.json", _mode(inputs={"Code": spec})))


def test_api_help_image_serves_only_the_active_modes_images(tmp_path: Path) -> None:
    """Images are picked by column and position of the active mode; nothing else can be read."""
    client = _client(tmp_path, "")
    modes = tmp_path / "share" / "modes"
    (modes / "help").mkdir(parents=True)
    (modes / "help" / "codes.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
    (modes / "help" / "table.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")
    _write(modes / "Help.json", _mode(inputs={
        "Checked by": {"help": "Who checked it", "help_images": ["help/codes.png", "help/table.svg", "help/gone.png"]},
    }))
    url = "/api/modes/help-image"
    assert client.get(url, params={"column": "Checked by", "index": 0}).status_code == 404  # no mode in use
    client.put("/api/modes/active", json={"name": "Help"})
    r = client.get(url, params={"column": "Checked by", "index": 0})
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content.endswith(b"fake")
    r = client.get(url, params={"column": "Checked by", "index": 1})
    assert r.headers["content-type"].startswith("image/svg+xml")
    assert "default-src 'none'" in r.headers["content-security-policy"]
    assert "not found" in client.get(url, params={"column": "Checked by", "index": 2}).json()["detail"]
    for params in ({"column": "Checked by", "index": 3}, {"column": "Checked by", "index": -1},
                   {"column": "Other", "index": 0}):
        assert client.get(url, params=params).status_code == 404, params
    items = client.get("/api/items").json()["input_options"]["Checked by"]
    assert items["help"] == "Who checked it" and len(items["help_images"]) == 3


def test_api_help_image_is_local_only(tmp_path: Path) -> None:
    """Like the other mode requests, images are not served to other computers."""
    _client(tmp_path, "")
    cfg = Config(sessions_dir=tmp_path / "s", modes_dir=tmp_path / "share" / "modes")
    remote = TestClient(create_app(cfg), client=("192.168.1.20", 50000))
    assert remote.get("/api/modes/help-image", params={"column": "x", "index": 0}).status_code == 403


def test_api_browse_lists_image_files(tmp_path: Path) -> None:
    """The browse dialog can list help images (all image types at once)."""
    client = _client(tmp_path, "")
    folder = tmp_path / "pics"
    folder.mkdir()
    for name in ("a.png", "b.JPG", "c.svg", "d.txt", "e.xlsx"):
        (folder / name).write_bytes(b"x")
    names = [f["name"] for f in client.get("/api/fs", params={"path": str(folder), "ext": "image"}).json()["files"]]
    assert names == ["a.png", "b.JPG", "c.svg"]
    assert client.get("/api/fs", params={"path": str(folder), "ext": ".txt"}).status_code == 400


def test_example_mode_has_help(tmp_path: Path) -> None:
    """The example mode shows the help feature (text only: no images in the repository)."""
    mode = load_mode(ROOT / "modes" / "Example" / "mode.json")
    assert mode.inputs["Serial number"].help and mode.inputs["Checked by"].help
    assert not any(spec.help_images for spec in mode.inputs.values())


# ---- modes in their own folders (0.13.0) ------------------------------------------

def _png(path: Path, content: bytes = b"\x89PNG one") -> Path:
    """A small file with a .png name (DLG does not look inside help images)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def test_move_into_folder_rewrites_paths_and_copies_help_images(tmp_path: Path) -> None:
    """<Name>.json → <Name>/mode.json; images from the modes folder copied into help/, the rest still found."""
    modes = tmp_path / "share" / "modes"
    _png(modes / "help" / "codes.png")
    _png(modes / "pics" / "codes.png", b"other")  # same name, different file: numbered
    outside = _png(tmp_path / "elsewhere" / "far.png")
    _write(modes / "Rig.json", _mode(items_file="../data/rig.xlsx", template_file=str(tmp_path / "t.docx"), inputs={
        "Code": {"help_images": ["help/codes.png", "pics/codes.png", "../../elsewhere/far.png", "help/gone.png",
                                 str(outside)]},
        "Class": {"help_images": ["help/codes.png"]}}))  # the same image in two columns: one copy
    new = move_into_folder(modes, "Rig")
    assert new == modes / "Rig" / "mode.json" and not (modes / "Rig.json").exists()
    mode = load_mode(new)
    assert mode.items_file == "../../data/rig.xlsx" and mode.template_file == str(tmp_path / "t.docx")
    assert mode.inputs["Code"].help_images == [
        "help/codes.png", "help/codes (2).png", "../../../elsewhere/far.png", "../help/gone.png", str(outside)]
    assert mode.inputs["Class"].help_images == ["help/codes.png"]
    assert sorted(f.name for f in (modes / "Rig" / "help").iterdir()) == ["codes (2).png", "codes.png"]
    assert (modes / "Rig" / "help" / "codes (2).png").read_bytes() == b"other"
    assert (modes / "help" / "codes.png").is_file()  # copied, not moved: other modes may use it
    assert apply_mode(Config(), mode, new.parent).items_file == tmp_path / "share" / "data" / "rig.xlsx"
    with pytest.raises(ModeError, match="already has its own folder"):
        _write(modes / "Rig.json", _mode())
        move_into_folder(modes, "Rig")
    with pytest.raises(ModeError, match="not found"):
        move_into_folder(modes, "Nope")


def test_copy_help_image(tmp_path: Path) -> None:
    """From outside: copied into help/ (same file reused, other file numbered); inside: used where it is."""
    folder = tmp_path / "modes" / "Rig"
    picked = _png(tmp_path / "pics" / "a.png")
    assert copy_help_image(picked, folder) == "help/a.png"
    assert copy_help_image(picked, folder) == "help/a.png"  # the same file again: no second copy
    assert copy_help_image(_png(tmp_path / "other" / "a.png", b"x"), folder) == "help/a (2).png"
    assert copy_help_image(_png(folder / "img" / "b.png"), folder) == "img/b.png"
    with pytest.raises(ModeError, match="help image type"):
        copy_help_image(_write(tmp_path / "x.txt", "x"), folder)
    with pytest.raises(ModeError, match="not found"):
        copy_help_image(tmp_path / "missing.png", folder)


def test_api_folder_modes_move_save_as_and_copy(tmp_path: Path) -> None:
    """The editor's endpoints: move into a folder, Save as with paths kept, copy an image, folder-relative columns."""
    client = _client(tmp_path, "Other")
    modes = tmp_path / "share" / "modes"
    assert client.get("/api/modes").json()["modes"][0]["in_folder"] is False
    got = client.get("/api/modes/file", params={"name": "Other"}).json()
    assert (got["in_folder"], got["folder"]) == (False, str(modes))
    moved = client.post("/api/modes/move-to-folder", json={"name": "Other"}).json()
    assert moved["in_folder"] and moved["mode"]["items_file"] == "../../data/rig items.xlsx"
    assert client.get("/api/items").json()["source"] == "rig items.xlsx"  # the active mode still works
    assert client.post("/api/modes/move-to-folder", json={"name": "Other"}).status_code == 400
    # Columns of the mode as edited count from its folder.
    r = client.post("/api/modes/columns", json={"name": "Other", "mode": moved["mode"]})
    assert r.status_code == 200, r.text
    # Save as: the new folder's paths point to the same files; images in the old folder are copied.
    _png(modes / "Other" / "help" / "x.png")
    mode = {**moved["mode"], "inputs": {"Checked by": {"help_images": ["help/x.png"]}}}
    r = client.put("/api/modes/file", json={"name": "Copy", "mode": mode, "from_name": "Other"})
    assert r.status_code == 200, r.text
    assert r.json()["mode"]["items_file"] == "../../data/rig items.xlsx"
    assert (modes / "Copy" / "help" / "x.png").is_file()
    # Add image: copied into the saved mode's help folder; an unsaved mode is refused.
    picked = _png(tmp_path / "pick.png")
    r = client.post("/api/modes/help-image/copy", json={"name": "Copy", "path": str(picked)})
    assert r.json() == {"image": "help/pick.png"} and (modes / "Copy" / "help" / "pick.png").is_file()
    assert client.post("/api/modes/help-image/copy", json={"name": "Unsaved", "path": str(picked)}).status_code == 404


# ---- renaming a mode (0.13.0) ---------------------------------------------------

def test_rename_mode_folder_and_single_file(tmp_path: Path) -> None:
    """The folder (or old single file) is renamed; the old name is remembered; taken names are refused."""
    modes = tmp_path / "modes"
    _write(modes / "Rig" / "mode.json", _mode(description="R"))
    _png(modes / "Rig" / "help" / "a.png")
    _write(modes / "Old.json", _mode())
    _write(modes / "Taken" / "mode.json", _mode())
    new = rename_mode(modes, "Rig", " Rig 2 ")
    assert new == modes / "Rig 2" / "mode.json" and (modes / "Rig 2" / "help" / "a.png").is_file()
    assert not (modes / "Rig").exists() and load_mode(new).former_names == ["Rig"]
    new = rename_mode(modes, "Rig 2", "Rig 3")
    assert load_mode(new).former_names == ["Rig", "Rig 2"]
    assert load_mode(rename_mode(modes, "Rig 3", "Rig")).former_names == ["Rig 2", "Rig 3"]  # back again
    assert rename_mode(modes, "Old", "Older") == modes / "Older.json"
    for old, new_name, fragment in [("Older", "Taken", "already exists"), ("Older", "Rig", "already exists"),
                                    ("Nope", "X", "not found"), ("Older", "Older", "same"), ("Older", "a/b", "not allowed")]:
        with pytest.raises(ModeError, match=fragment):
            rename_mode(modes, old, new_name)


def test_former_names_find_the_mode(tmp_path: Path) -> None:
    """Settings that still name the old mode use the renamed one; former names are left out of a fresh file."""
    modes = tmp_path / "modes"
    _write(modes / "Rig" / "mode.json", _mode(id_column="TC ID"))
    assert "former_names" not in json.loads((modes / "Rig" / "mode.json").read_text(encoding="utf-8"))
    save_mode(Mode(), modes / "Plain" / "mode.json")
    assert "former_names" not in json.loads((modes / "Plain" / "mode.json").read_text(encoding="utf-8"))
    rename_mode(modes, "Rig", "Bench")
    settings = effective_settings(Config(modes_dir=modes, active_mode="Rig"))
    assert (settings.mode_name, settings.config.id_column, settings.warning) == ("Bench", "TC ID", "")
    assert [(e.name, e.former_names) for e in list_modes(modes)] == [("Bench", ("Rig",)), ("Plain", ())]


def test_api_rename_keeps_the_active_mode_and_former_names(tmp_path: Path) -> None:
    """Renaming the active mode keeps DLG in it; saving it keeps the former names; another user's setting follows."""
    path = tmp_path / "config.toml"
    cfg = load_config(path)
    cfg.modes_dir = tmp_path / "modes"
    _write(cfg.modes_dir / "Rig" / "mode.json", _mode(description="R"))
    client = TestClient(create_app(cfg, config_path=path), client=LOCAL)
    client.put("/api/modes/active", json={"name": "Rig"})
    r = client.post("/api/modes/rename", json={"name": "Rig", "new_name": "Bench"})
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "Bench" and r.json()["mode"]["former_names"] == ["Rig"]
    state = client.get("/api/modes").json()
    assert (state["selected"], state["active"]) == ("Bench", "Bench") and load_config(path).active_mode == "Bench"
    assert state["modes"][0]["former_names"] == ["Rig"]
    assert client.put("/api/modes/file", json={"name": "Bench", "from_name": "Bench", "overwrite": True,
                                                "mode": {"description": "B"}}).status_code == 200
    assert load_mode(cfg.modes_dir / "Bench" / "mode.json").former_names == ["Rig"]
    r = client.put("/api/modes/file", json={"name": "Copy", "from_name": "Bench", "mode": {"description": "C"}})
    assert r.json()["mode"]["former_names"] == []  # a copy does not claim the old names
    assert client.post("/api/modes/rename", json={"name": "Bench", "new_name": "Copy"}).status_code == 400
    # Someone else's settings still say "Rig": DLG finds Bench and updates them.
    other = tmp_path / "other.toml"
    cfg2 = load_config(other)
    cfg2.modes_dir, cfg2.active_mode = cfg.modes_dir, "Rig"
    state = TestClient(create_app(cfg2, config_path=other), client=LOCAL).get("/api/modes").json()
    assert (state["active"], state["selected"], state["warning"]) == ("Bench", "Bench", "")
    assert load_config(other).active_mode == "Bench"
