"""Shared test setup. Tests never touch real user folders: every test gets its own temp home."""
import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    home = tmp_path / "uhome"
    monkeypatch.setenv("UTILITYBOX_HOME", str(home))
    return home


@pytest.fixture
def work(tmp_path):
    d = tmp_path / "work"
    d.mkdir()
    return d


@pytest.fixture
def out(tmp_path):
    d = tmp_path / "out"
    d.mkdir()
    return d


@pytest.fixture
def sample_png(work):
    from PIL import Image
    p = work / "sample.png"
    img = Image.new("RGBA", (120, 80), (200, 40, 40, 255))
    img.paste((20, 120, 230, 255), (60, 0, 120, 80))
    img.save(p)
    return p


@pytest.fixture
def sample_pdf(work):
    from pypdf import PdfWriter
    p = work / "sample.pdf"
    w = PdfWriter()
    for _ in range(3):
        w.add_blank_page(width=300, height=300)
    with open(p, "wb") as fh:
        w.write(fh)
    return p


