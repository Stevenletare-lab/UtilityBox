import base64 as b64
import json
from pathlib import Path

import pytest
from PIL import Image

from app.core.tool_api import ToolContext, ToolError
from app.tools.developer import base64_tool, hash_tool, json_tool, text_diff
from app.tools.documents import compressor as pdf_comp
from app.tools.documents import image_to_pdf, merger, splitter
from app.tools.everyday import qr_code, unit_converter
from app.tools.files import batch_renamer as br
from app.tools.files import duplicates, folder_size
from app.tools.image import color_extractor, compressor, converter, resizer

from tests.helpers import requires_ffmpeg, ffmpeg_path


def ctx(out, ff=None):
    return ToolContext(out, ff)


# ---------- image ----------
def test_converter_png_to_webp_and_jpg_no_alpha_crash(sample_png, out):
    r = converter.run({"files": [sample_png], "format": "WEBP", "quality": 85, "keep_metadata": False}, ctx(out))
    assert r.succeeded and r.outputs[0].suffix == ".webp"
    assert Image.open(r.outputs[0]).format == "WEBP"
    r = converter.run({"files": [sample_png], "format": "JPG", "quality": 85, "keep_metadata": False}, ctx(out))
    assert Image.open(r.outputs[0]).mode == "RGB"  # transparency flattened, no exception


def test_converter_batch_isolates_bad_file(sample_png, work, out):
    bad = work / "broken.png"
    bad.write_bytes(b"not an image")
    r = converter.run({"files": [bad, sample_png], "format": "PNG", "quality": 90, "keep_metadata": False}, ctx(out))
    assert len(r.succeeded) == 1 and len(r.failed) == 1
    assert "not a supported image" in r.failed[0].message


def test_compressor_reports_no_change_honestly(sample_png, out):
    r = compressor.run({"files": [sample_png], "format": "Keep original format", "quality": 95,
                        "reduce_colors": False, "strip_metadata": True}, ctx(out))
    row = r.tables[0].rows[0]
    assert row[0] == "sample.png"
    assert r.items[0].ok


def test_resizer_keeps_aspect_ratio_and_never_writes_over_original(sample_png, out):
    r = resizer.run({"files": [sample_png], "mode": "Pixels", "preset": "Custom", "width": 60, "height": 0,
                     "lock": True, "percent": 50, "format": "Same as original", "quality": 90}, ctx(out))
    assert Image.open(r.outputs[0]).size == (60, 40)
    assert Image.open(sample_png).size == (120, 80)


def test_resizer_rejects_missing_size(sample_png, out):
    with pytest.raises(ToolError):
        resizer.target_size(120, 80, {"mode": "Pixels", "preset": "Custom", "width": 0, "height": 0, "lock": True})


def test_color_extractor_returns_sorted_hex(sample_png, out):
    r = color_extractor.run({"file": sample_png, "count": 3, "save_palette": False}, ctx(out))
    hexes = [h for h, _ in r.swatches]
    assert all(h.startswith("#") and len(h) == 7 for h in hexes)
    assert r.tables[0].rows[0][2].endswith("%")


# ---------- documents ----------
def test_splitter_extract_and_each_page(sample_pdf, out):
    from pypdf import PdfReader
    r = splitter.run({"file": sample_pdf, "mode": splitter.M_EXTRACT, "ranges": "1, 3", "n": 1}, ctx(out))
    assert len(PdfReader(str(r.outputs[0])).pages) == 2
    r = splitter.run({"file": sample_pdf, "mode": splitter.M_EACH, "ranges": "", "n": 1}, ctx(out))
    assert len(r.outputs) == 3


def test_splitter_rejects_out_of_range(sample_pdf, out):
    with pytest.raises(ToolError, match="out of range"):
        splitter.run({"file": sample_pdf, "mode": splitter.M_EXTRACT, "ranges": "9", "n": 1}, ctx(out))


def test_splitter_every_n(sample_pdf, out):
    assert len(splitter.plan(splitter.M_EVERY, 7, "", 3)) == 3


def test_merger_needs_two_files(sample_pdf, out):
    with pytest.raises(ToolError, match="at least two"):
        merger.run({"files": [sample_pdf], "output_name": "m"}, ctx(out))


def test_merger_combines_pages(sample_pdf, out):
    from pypdf import PdfReader
    r = merger.run({"files": [sample_pdf, sample_pdf], "output_name": "m"}, ctx(out))
    assert len(PdfReader(str(r.outputs[0])).pages) == 6


def test_invalid_pdf_is_reported_not_crashing(work, out):
    bad = work / "bad.pdf"
    bad.write_bytes(b"nope")
    r = pdf_comp.run({"files": [bad], "recompress": False, "quality": 70}, ctx(out))
    assert r.failed and "not a valid" in r.failed[0].message


def test_pdf_compressor_is_honest_and_keeps_original(sample_pdf, out):
    before = sample_pdf.read_bytes()
    r = pdf_comp.run({"files": [sample_pdf], "recompress": False, "quality": 70}, ctx(out))
    assert sample_pdf.read_bytes() == before  # the original is never touched
    item = r.items[0]
    assert item.ok
    if item.outputs:
        assert item.outputs[0].stat().st_size < len(before)
    else:
        assert "No meaningful reduction" in item.message and list(out.iterdir()) == []


def test_image_to_pdf_page_size(sample_png, out):
    from pypdf import PdfReader
    r = image_to_pdf.run({"files": [sample_png], "page_size": "A4", "orientation": "Portrait", "margin": 10,
                          "dpi": "150", "output_name": "scan"}, ctx(out))
    box = PdfReader(str(r.outputs[0])).pages[0].mediabox
    assert round(float(box.width)) == round(210 / 25.4 * 72)


def test_page_pixels_orientation():
    assert image_to_pdf.page_pixels("A4", "Landscape", 10, 10, 100)[0] > image_to_pdf.page_pixels("A4", "Landscape", 10, 10, 100)[1]


# ---------- developer ----------
def test_json_format_sort_minify():
    out, status = json_tool.process('{"b":1,"a":[1,2]}', json_tool.A_FORMAT, "2", True)
    assert out.index('"a"') < out.index('"b"') and "Valid" in status
    out, _ = json_tool.process('{"b": 1}', json_tool.A_MINIFY, "2", False)
    assert out == '{"b":1}'


def test_json_error_points_to_position():
    with pytest.raises(ToolError, match="line 1, column"):
        json_tool.process('{"a":1,,}', json_tool.A_VALIDATE, "2", False)


def test_base64_roundtrip_and_malformed():
    r = base64_tool.run({"mode": "Encode", "source": "Text", "text": "héllo", "file": None, "urlsafe": False}, ctx(Path(".")))
    back = base64_tool.run({"mode": "Decode", "source": "Text", "text": r.text, "file": None, "urlsafe": False}, ctx(Path(".")))
    assert back.text == "héllo"
    with pytest.raises(ToolError, match="Not valid Base64"):
        base64_tool.run({"mode": "Decode", "source": "Text", "text": "!!!", "file": None, "urlsafe": False}, ctx(Path(".")))


def test_hash_known_vector_and_verify(work, out):
    f = work / "f.bin"
    f.write_bytes(b"hello")
    expected = "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"
    r = hash_tool.run({"source": "Files", "files": [f], "text": "", "algorithm": "SHA-256", "expected": expected}, ctx(out))
    assert r.message == "Expected hash MATCHES"
    r = hash_tool.run({"source": "Files", "files": [f], "text": "", "algorithm": "SHA-256", "expected": "00"}, ctx(out))
    assert "does NOT match" in r.message


def test_text_diff_counts_and_filters():
    r = text_diff.run({"left": "a\nb\nc", "right": "a\nB\nc\nd", "left_file": None, "right_file": None,
                       "ignore_ws": False, "context": "Changes only"}, ctx(Path(".")))
    assert r.message == "1 added, 0 removed, 1 changed"
    assert "<span" in r.html


def test_text_diff_large_input_is_fast():
    import time
    big = "\n".join(f"line {i}" for i in range(20000))
    t = time.time()
    text_diff.run({"left": big, "right": big.replace("line 500", "x 500"), "left_file": None, "right_file": None,
                   "ignore_ws": False, "context": "Changes only"}, ctx(Path(".")))
    assert time.time() - t < 10


# ---------- files ----------
def test_renamer_detects_conflict_and_invalid_names(work):
    (work / "a.txt").write_text("1")
    (work / "b.txt").write_text("2")
    plan = br.plan_renames([work / "a.txt", work / "b.txt"], br.RenameOptions(find="a", replace="b"))
    assert plan[0].status == "Conflict"  # would become b.txt, which exists and is not in the batch
    plan = br.plan_renames([work / "a.txt"], br.RenameOptions(prefix="bad|"))
    assert plan[0].status == "Invalid"


def test_renamer_numbering_and_undo(work, monkeypatch, tmp_path):
    monkeypatch.setenv("UTILITYBOX_HOME", str(tmp_path / "uh"))
    for n in "abc":
        (work / f"{n}.txt").write_text(n)
    files = sorted(work.glob("*.txt"))
    plan = br.plan_renames(files, br.RenameOptions(numbering="Prefix", padding=2))
    assert [i.new_name for i in plan] == ["01_a.txt", "02_b.txt", "03_c.txt"]
    res = br.apply_plan(plan)
    assert len(res.renamed) == 3
    assert (work / "01_a.txt").read_text() == "a"
    out = br.undo(res.undo_log)
    assert len(out.renamed) == 3 and (work / "a.txt").exists()


def test_renamer_refuses_to_apply_with_conflicts(work):
    (work / "x.txt").write_text("1")
    (work / "y.txt").write_text("2")
    plan = br.plan_renames([work / "x.txt"], br.RenameOptions(find="x", replace="y"))
    with pytest.raises(ToolError):
        br.apply_plan(plan)
    assert (work / "x.txt").exists()


def test_duplicates_group_by_content_and_never_delete(work):
    (work / "one").mkdir()
    (work / "one" / "a.bin").write_bytes(b"same" * 1000)
    (work / "b.bin").write_bytes(b"same" * 1000)
    (work / "c.bin").write_bytes(b"diff" * 1000)
    (work / "same_size.bin").write_bytes(b"xxxx" * 1000)
    groups, _ = duplicates.find_duplicates([work], ctx(work / "o"))
    assert len(groups) == 1 and len(groups[0].files) == 2
    assert all(p.exists() for p in [work / "one" / "a.bin", work / "b.bin"])


def test_folder_size_skips_symlink_loops(work):
    (work / "d").mkdir()
    (work / "d" / "f.txt").write_text("x" * 100)
    try:
        (work / "d" / "loop").symlink_to(work)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not available")
    r = folder_size.scan(work, ctx(work / "o"))
    assert r["links"] == 1 and r["total"] == 100


# ---------- everyday ----------
@pytest.mark.parametrize("cat,val,a,b,expected", [
    ("Length", "1", "Mile (mi)", "Kilometer (km)", "1.609344"),
    ("Temperature", "100", "Celsius (°C)", "Fahrenheit (°F)", "212"),
    ("Temperature", "-40", "Fahrenheit (°F)", "Celsius (°C)", "-40"),
    ("Data size (decimal, SI)", "1", "Gigabyte (GB = 1000³ B)", "Megabyte (MB = 1000² B)", "1000"),
    ("Data size (binary, IEC)", "1", "Gibibyte (GiB = 1024³ B)", "Mebibyte (MiB = 1024² B)", "1024"),
])
def test_unit_conversions(cat, val, a, b, expected):
    r = unit_converter.run({"category": cat, "value": val, "from_unit": a, "to_unit": b}, ctx(Path(".")))
    assert r.text.endswith(expected + " " + b)


def test_unit_rejects_bad_input_and_absolute_zero():
    with pytest.raises(ToolError):
        unit_converter.run({"category": "Length", "value": "abc", "from_unit": "Meter (m)", "to_unit": "Foot (ft)"}, ctx(Path(".")))
    with pytest.raises(ToolError, match="absolute zero"):
        unit_converter.run({"category": "Temperature", "value": "-300", "from_unit": "Celsius (°C)", "to_unit": "Kelvin (K)"}, ctx(Path(".")))


def test_qr_png_svg_and_bad_color(out):
    r = qr_code.run({"text": "https://example.com", "format": "PNG + SVG", "error_correction": "Medium (15%)",
                     "scale": 4, "border": 2, "dark": "#000000", "light": "#FFFFFF", "name": "q"}, ctx(out))
    assert {o.suffix for o in r.outputs} == {".png", ".svg"}
    with pytest.raises(ToolError, match="valid color"):
        qr_code.run({"text": "x", "format": "PNG", "error_correction": "Low (7%)", "scale": 4, "border": 2,
                     "dark": "red", "light": "#FFFFFF", "name": "q"}, ctx(out))


# ---------- media (needs FFmpeg) ----------
@requires_ffmpeg
def test_video_to_gif_and_converter(work, out):
    import subprocess
    from app.tools.media import video_converter, video_to_gif
    src = work / "t.mp4"
    subprocess.run([ffmpeg_path(), "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=10:duration=2",
                    "-c:v", "mpeg4", "-y", str(src)], check=True)
    c = ctx(out, ffmpeg_path())
    r = video_to_gif.run({"file": src, "start": 0, "length": 1, "width": 80, "fps": 5, "loop": True}, c)
    assert r.outputs[0].suffix == ".gif"
    r = video_converter.run({"files": [src], "preset": "MKV – remux only (fast, no quality loss)",
                             "resolution": "Keep original"}, c)
    assert r.succeeded


def test_video_without_ffmpeg_gives_install_hint(work, out):
    from app.tools.media import video_converter
    c = ToolContext(out, None)
    with pytest.raises(ToolError, match="FFmpeg was not found"):
        video_converter.run({"files": [work / "x.mp4"], "preset": next(iter(video_converter.PRESETS)),
                             "resolution": "Keep original"}, c)


def test_gif_plan_pure_function():
    w, h, secs, frames = __import__("app.tools.media.video_to_gif", fromlist=["plan"]).plan(1920, 1080, 10.0, 2.0, 3.0, 480, 10)
    assert (w, h) == (480, 270) and secs == 3.0 and frames == 30
