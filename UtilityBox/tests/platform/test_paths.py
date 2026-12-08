"""Platform path rules. Windows-specific branches are covered by reading the code paths, and are
verified on real Windows separately (see docs/COMPATIBILITY.md); this file checks portable behaviour."""
from pathlib import PurePosixPath, PureWindowsPath

from app.core.file_manager import safe_filename


def test_names_never_contain_separators_for_either_os():
    raw = "dir/sub\\file:name"
    s = safe_filename(raw)
    assert "/" not in s and "\\" not in s and ":" not in s
    assert PurePosixPath(s).name == s and PureWindowsPath(s).name == s


def test_unicode_names_survive():
    assert safe_filename("Laporan Keuangan 2026 — résumé.pdf") == "Laporan Keuangan 2026 — résumé.pdf"
