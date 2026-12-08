from __future__ import annotations

from ...core.file_manager import safe_filename
from ...core.tool_api import Param, ToolContext, ToolResult, ToolSpec, as_paths, run_batch
from ._ffmpeg import VIDEO_EXTS, need_encoder, probe, run_ffmpeg

_H264 = ["-c:v", "libx264", "-pix_fmt", "yuv420p"]
# name -> (extension, ffmpeg args, required encoders)
PRESETS: dict[str, tuple[str, list[str], tuple[str, ...]]] = {
    "MP4 – H.264, balanced (recommended)": ("mp4", [*_H264, "-preset", "medium", "-crf", "23", "-c:a", "aac",
                                                     "-b:a", "160k", "-movflags", "+faststart"], ("libx264",)),
    "MP4 – H.264, small file": ("mp4", [*_H264, "-preset", "slow", "-crf", "28", "-c:a", "aac", "-b:a", "128k",
                                        "-movflags", "+faststart"], ("libx264",)),
    "MP4 – H.264, high quality": ("mp4", [*_H264, "-preset", "slow", "-crf", "18", "-c:a", "aac", "-b:a", "192k",
                                          "-movflags", "+faststart"], ("libx264",)),
    "WebM – VP9 + Opus": ("webm", ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-row-mt", "1",
                                    "-c:a", "libopus", "-b:a", "128k"], ("libvpx-vp9", "libopus")),
    "MKV – H.264": ("mkv", [*_H264, "-preset", "medium", "-crf", "23", "-c:a", "aac", "-b:a", "160k"], ("libx264",)),
    "MKV – remux only (fast, no quality loss)": ("mkv", ["-c", "copy"], ()),
}
RESOLUTIONS = {"Keep original": 0, "1080p": 1080, "720p": 720, "480p": 480, "360p": 360}


def build_args(preset: str, resolution: str) -> tuple[str, list[str], tuple[str, ...]]:
    ext, args, enc = PRESETS[preset]
    args = list(args)
    h = RESOLUTIONS[resolution]
    if h and "copy" not in args:
        args = ["-vf", f"scale=-2:min({h}\\,ih)", *args]  # never upscale
    return ext, args, enc


def run(p: dict, ctx: ToolContext) -> ToolResult:
    ctx.require_ffmpeg()
    ext, args, enc = build_args(p["preset"], p["resolution"])
    need_encoder(ctx, *enc)

    def one(f):
        info = probe(ctx.ffmpeg, f)  # type: ignore[arg-type]
        out = run_ffmpeg(ctx, f, args, ctx.output_dir / f"{safe_filename(f.stem)}.{ext}", info.duration)
        return [out]

    return run_batch(as_paths(p["files"]), one, ctx, "Converting")


SPEC = ToolSpec(
    id="video-converter", name="Video Converter", category="Media", icon="film",
    description="Convert videos with FFmpeg: MP4, WebM, MKV, with sensible presets and live progress.",
    keywords=("video", "convert", "mp4", "webm", "mkv", "mov", "avi", "ffmpeg", "compress", "resolution"),
    accepts=VIDEO_EXTS, needs_ffmpeg=True, batch=True, run=run, run_label="Convert videos",
    params=[
        Param("files", "Videos", "files", filters=VIDEO_EXTS),
        Param("preset", "Preset", "choice", next(iter(PRESETS)), choices=list(PRESETS)),
        Param("resolution", "Maximum height", "choice", "Keep original", choices=list(RESOLUTIONS),
              show_if={"preset": [k for k in PRESETS if "remux" not in k]}),
    ],
)
