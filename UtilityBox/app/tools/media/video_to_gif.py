from __future__ import annotations

from ...core.file_manager import safe_filename
from ...core.tool_api import ItemResult, Param, ToolContext, ToolError, ToolResult, ToolSpec, as_paths
from ._ffmpeg import VIDEO_EXTS, probe, run_ffmpeg

MAX_SECONDS = 60


def plan(info_w: int, info_h: int, info_dur: float, start: float, length: float, width: int, fps: int):
    """Output size and frame estimate. Pure function so it can be tested and reused by the live hint."""
    w = min(width, info_w) if info_w else width
    h = round(info_h * w / info_w / 2) * 2 if info_w else 0
    avail = max(0.0, info_dur - start) if info_dur else length
    secs = min(length, avail) if length > 0 else avail
    return w, h, secs, int(secs * fps)


def _estimate(p: dict, ffmpeg: str | None) -> str:
    """Live hint under the form: what the GIF will look like with the current settings."""
    from pathlib import Path
    f = p.get("file")
    if not f or not ffmpeg:
        return "Choose a video to see the estimated output."
    try:
        info = probe(ffmpeg, Path(f))
    except ToolError as e:
        return str(e)
    w, h, secs, frames = plan(info.width, info.height, info.duration, float(p["start"]), float(p["length"]),
                              int(p["width"]), int(p["fps"]))
    if secs <= 0:
        return "The start time is past the end of the video."
    return f"Source {info.width}×{info.height}, {info.duration:.1f}s → GIF {w}×{h}px, {secs:.1f}s, ~{frames} frames."


def run(p: dict, ctx: ToolContext) -> ToolResult:
    ctx.require_ffmpeg()
    files = as_paths(p["file"])
    if not files:
        raise ToolError("Choose a video first.")
    f = files[0]
    info = probe(ctx.ffmpeg, f)  # type: ignore[arg-type]
    if not info.has_video:
        raise ToolError(f"{f.name} has no video stream.")
    start, length, width, fps = float(p["start"]), float(p["length"]), int(p["width"]), int(p["fps"])
    w, h, secs, frames = plan(info.width, info.height, info.duration, start, length, width, fps)
    if secs <= 0:
        raise ToolError("The start time is past the end of the video.")
    if secs > MAX_SECONDS:
        raise ToolError(f"GIFs longer than {MAX_SECONDS}s get huge. Set a shorter length.")
    vf = (f"fps={fps},scale={w}:-2:flags=lanczos,split[s0][s1];[s0]palettegen=stats_mode=diff[p];"
          f"[s1][p]paletteuse=dither=bayer:bayer_scale=5")
    args = ["-ss", f"{start}", "-t", f"{secs}", "-an", "-vf", vf, "-loop", "0" if p["loop"] else "-1"]
    # -ss after -i keeps frame accuracy; fine for short clips
    out = run_ffmpeg(ctx, f, args, ctx.output_dir / f"{safe_filename(f.stem)}.gif", secs)
    mb = out.stat().st_size / 1e6
    return ToolResult(items=[ItemResult(out.name, True, f"{w}×{h}px, ~{frames} frames, {mb:.1f} MB", [out])],
                      message=f"GIF created: {w}×{h}px, {frames} frames")


SPEC = ToolSpec(
    id="video-to-gif", name="Video to GIF", category="Media", icon="image-play",
    description="Turn a clip into an optimized GIF. Pick start, length, size and frame rate.",
    keywords=("gif", "video", "animation", "clip", "meme", "ffmpeg"),
    accepts=VIDEO_EXTS, needs_ffmpeg=True, run=run, run_label="Create GIF", estimate=_estimate,
    params=[
        Param("file", "Video", "file", filters=VIDEO_EXTS),
        Param("start", "Start (seconds)", "float", 0.0, min=0, max=86400),
        Param("length", "Length (seconds, 0 = to the end)", "float", 5.0, min=0, max=MAX_SECONDS),
        Param("width", "Width (px)", "int", 480, min=64, max=1920),
        Param("fps", "Frames per second", "int", 12, min=1, max=30),
        Param("loop", "Loop forever", "bool", True),
    ],
)
