"""Workflows across modules: real job queue, recipes, batch with failures, cancellation."""
import threading
import time

import pytest
from PIL import Image

from app.core import recipes as rc
from app.core.history import History
from app.core.job_manager import CANCELLED, COMPLETED, FAILED, JobManager
from app.core.tool_api import Cancelled, ItemResult, ToolContext, ToolResult
from app.tools import load_all
from app.tools.image import converter


def wait_done(qapp, jobs, job, timeout=20):
    t = time.time()
    while not job.is_finished and time.time() - t < timeout:
        qapp.processEvents()
        time.sleep(0.01)
    assert job.is_finished, "job did not finish"


@pytest.fixture
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_job_runs_in_background_and_records_history(qapp, tmp_path, sample_png, out):
    hist = History(tmp_path / "h.db")
    jobs = JobManager(hist)
    spec = load_all().get("image-converter")
    job = jobs.submit(spec, {"files": [sample_png], "format": "WEBP", "quality": 80, "keep_metadata": False},
                      out, None)
    wait_done(qapp, jobs, job)
    assert job.status == COMPLETED
    assert job.outputs and job.outputs[0].exists()
    assert hist.recent()[0].status == COMPLETED


def test_failed_item_does_not_stop_others(qapp, tmp_path, sample_png, work, out):
    jobs = JobManager()
    bad = work / "bad.png"
    bad.write_bytes(b"x")
    spec = load_all().get("image-converter")
    job = jobs.submit(spec, {"files": [bad, sample_png, bad], "format": "PNG", "quality": 90, "keep_metadata": False},
                      out, None)
    wait_done(qapp, jobs, job)
    assert len(job.result.succeeded) == 1 and len(job.result.failed) == 2


def test_cancel_running_job(qapp, out):
    jobs = JobManager()

    def slow(ctx: ToolContext) -> ToolResult:
        items = []
        for i in range(500):
            ctx.check_cancel()
            time.sleep(0.01)
            items.append(ItemResult(str(i), True))
        return ToolResult(items=items)

    job = jobs.submit_fn("slow", "Slow", [], out, None, slow)
    time.sleep(0.1)
    jobs.cancel(job.id)
    wait_done(qapp, jobs, job)
    assert job.status == CANCELLED


def test_cancel_waiting_job_never_runs(qapp, out):
    jobs = JobManager(max_parallel=1)
    gate = threading.Event()
    jobs.submit_fn("block", "Block", [], out, None, lambda c: (gate.wait(5), ToolResult())[1])
    ran = []
    waiting = jobs.submit_fn("w", "Waiting", [], out, None, lambda c: (ran.append(1), ToolResult())[1])
    jobs.cancel(waiting.id)
    gate.set()
    wait_done(qapp, jobs, waiting)
    assert waiting.status == CANCELLED and ran == []


def test_unexpected_exception_is_contained(qapp, out):
    jobs = JobManager()

    def boom(ctx):
        raise KeyError("surprise")

    job = jobs.submit_fn("boom", "Boom", [], out, None, boom)
    wait_done(qapp, jobs, job)
    assert job.status == FAILED and "KeyError" in job.error


def test_recipe_end_to_end(tmp_path, sample_png, out):
    labels = ["Shrink to max 1920 px wide", "Convert to WEBP", "Compress (quality 80)"]
    assert rc.validate(labels, {"png"}) == []
    r = rc.run_recipe([sample_png], labels, out, ToolContext(out))
    assert r.succeeded and r.outputs[0].suffix == ".webp"
    assert Image.open(r.outputs[0]).format == "WEBP"


def test_recipe_rejects_bad_chain_and_roundtrips_json(tmp_path):
    assert rc.validate([], {"png"})
    assert rc.validate(["Convert to WEBP"], {"pdf"})
    p = tmp_path / "r.json"
    rc.save_recipe(p, "demo", ["Resize to 50%", "Convert to JPG"])
    assert rc.load_recipe(p) == ("demo", ["Resize to 50%", "Convert to JPG"])
    p.write_text('{"format":"other","steps":[]}', encoding="utf-8")
    with pytest.raises(ValueError):
        rc.load_recipe(p)


def test_recipe_never_upscales(tmp_path, out):
    small = tmp_path / "s.png"
    Image.new("RGB", (320, 240), "red").save(small)
    r = rc.run_recipe([small], ["Shrink to max 1920 px wide"], out, ToolContext(out))
    assert Image.open(r.outputs[0]).size == (320, 240)


def test_cancelled_exception_carries_partial_items():
    c = Cancelled([ItemResult("a", True)])
    assert len(c.partial) == 1
