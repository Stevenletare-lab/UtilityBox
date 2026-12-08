import json
from pathlib import Path

import pytest

from app.core import file_manager as fm
from app.core import platform_utils as pu
from app.core.history import History
from app.core.settings import Settings
from app.core.tool_api import ToolContext
from app.core.tool_registry import ToolRegistry
from app.core.util import human_size, parse_pages
from app.tools import load_all


# ---------- util ----------
@pytest.mark.parametrize("text,total,expected", [
    ("1", 5, [(1, 1)]), ("1-3, 5", 6, [(1, 3), (5, 5)]), ("2-", 4, [(2, 4)]), ("-2", 4, [(1, 2)]),
])
def test_parse_pages_valid(text, total, expected):
    assert parse_pages(text, total) == expected


@pytest.mark.parametrize("text,total,msg", [
    ("", 3, "Enter a page range"), ("abc", 3, "not a valid"), ("4", 3, "out of range"),
    ("3-1", 3, "backwards"), ("0", 3, "start at 1"),
])
def test_parse_pages_invalid(text, total, msg):
    with pytest.raises(ValueError, match=msg):
        parse_pages(text, total)


def test_human_size_decimal_vs_binary():
    assert human_size(1000) == "1.0 KB"
    assert human_size(1024, binary=True) == "1.0 KiB"
    assert human_size(512) == "512 B"


# ---------- safe file handling ----------
@pytest.mark.parametrize("raw,expected", [
    ("a/b\\c:d*?", "a_b_c_d__"), ("CON", "_CON"), ("  ..  ", "output"), ("ok name.txt", "ok name.txt"),
])
def test_safe_filename(raw, expected):
    assert fm.safe_filename(raw) == expected


def test_validate_new_name_rules():
    assert fm.validate_new_name("good.txt") == ""
    assert "characters" in fm.validate_new_name("bad|name")
    assert "Reserved" in fm.validate_new_name("NUL.txt")
    assert fm.validate_new_name("") != ""


def test_atomic_output_never_overwrites(out):
    target = out / "result.txt"
    target.write_text("original", encoding="utf-8")
    p1 = fm.write_text(target, "new one")
    p2 = fm.write_text(target, "new two")
    assert target.read_text(encoding="utf-8") == "original"
    assert p1.name == "result (1).txt" and p2.name == "result (2).txt"
    assert p2.read_text(encoding="utf-8") == "new two"


def test_atomic_output_leaves_no_temp_file_on_error(out):
    with pytest.raises(RuntimeError):
        with fm.atomic_output(out / "x.bin") as o:
            o.tmp.write_bytes(b"partial")
            raise RuntimeError("boom")
    assert list(out.iterdir()) == []


def test_move_unique_keeps_both(out, work):
    src = work / "dup.bin"
    src.write_bytes(b"a")
    (out / "dup.bin").write_bytes(b"existing")
    moved = fm.move_unique(src, out)
    assert moved.name == "dup (1).bin"
    assert (out / "dup.bin").read_bytes() == b"existing"
    assert not src.exists()


# ---------- settings and history ----------
def test_settings_persist_and_recover_from_corruption(tmp_path):
    p = tmp_path / "s.json"
    s = Settings(p)
    s.set("theme", "dark")
    s.toggle_favorite("qr-generator")
    assert Settings(p).get("theme") == "dark"
    assert Settings(p).is_favorite("qr-generator")
    p.write_text("{not json", encoding="utf-8")
    s2 = Settings(p)
    assert s2.get("theme") == "system"
    assert (tmp_path / "s.json.bad").exists()


def test_recent_tools_are_unique_and_capped():
    s = Settings(Path("/nonexistent/x/settings.json"))
    for i in range(12):
        s.touch_recent(f"t{i}")
    s.touch_recent("t3")
    rec = s.get("recent_tools")
    assert rec[0] == "t3" and len(rec) == 8 and len(set(rec)) == len(rec)


def test_history_stores_names_not_contents(tmp_path, work):
    secret = work / "salary-2026.xlsx"
    secret.write_bytes(b"CONFIDENTIAL")
    h = History(tmp_path / "h.db")
    h.add("pdf-merger", "PDF Merger", [str(secret)], [str(work / "m.pdf")], "Completed")
    e = h.recent()[0]
    assert e.inputs == ["salary-2026.xlsx"]
    assert "CONFIDENTIAL" not in json.dumps(e.__dict__)
    h.clear()
    assert h.recent() == []


def test_history_disabled_writes_nothing(tmp_path):
    h = History(tmp_path / "h.db", enabled=False)
    h.add("x", "X", ["a"], [], "Completed")
    assert h.recent() == []


# ---------- registry ----------
def test_registry_has_exactly_twenty_tools_in_six_categories():
    reg = load_all()
    assert len(reg.all()) == 20
    counts = {c: len(v) for c, v in reg.by_category().items()}
    assert counts == {"Image": 4, "Documents": 4, "Media": 3, "Developer": 4, "Files": 3, "Everyday": 2}


def test_registry_search_ranks_name_first():
    reg = load_all()
    assert reg.search("pdf")[0].name.startswith("PDF")
    assert reg.search("zzz-nothing") == []
    assert [t.id for t in reg.search("json")][:1] == ["json-formatter"]


def test_registry_rejects_duplicate_and_unknown_category():
    from app.core.tool_api import ToolSpec
    reg = ToolRegistry()
    spec = ToolSpec("a", "A", "Image", "d", "image")
    reg.register(spec)
    with pytest.raises(ValueError):
        reg.register(spec)
    with pytest.raises(ValueError):
        reg.register(ToolSpec("b", "B", "Nope", "d", "image"))


def test_smart_drop_matches_extensions():
    reg = load_all()
    ids = {t.id for t in reg.for_extensions({"pdf"})}
    assert {"pdf-merger", "pdf-splitter", "pdf-compressor"} <= ids
    assert "batch-renamer" in ids  # accepts any file


# ---------- platform paths ----------
def test_dirs_follow_override(isolated_home):
    assert pu.config_dir() == isolated_home / "config"
    assert pu.data_dir() == isolated_home / "data"
    assert pu.default_output_dir() == isolated_home / "output"


def test_all_directories_are_absolute_paths(monkeypatch):
    monkeypatch.delenv("UTILITYBOX_HOME", raising=False)
    for d in (pu.config_dir(), pu.data_dir(), pu.cache_dir(), pu.default_output_dir()):
        assert isinstance(d, Path) and d.is_absolute()
