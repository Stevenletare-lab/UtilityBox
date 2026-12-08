from __future__ import annotations

from ...core.file_manager import safe_filename
from ...core.tool_api import Param, ToolContext, ToolResult, ToolSpec, as_paths, run_batch
from ._ffmpeg import AUDIO_EXTS, VIDEO_EXTS, need_encoder, probe, run_ffmpeg

# label -> (extension, codec args, encoder, lossy)
FORMATS = {
    "MP3": ("mp3", ["-c:a", "libmp3lame"], "libmp3lame", True),
    "AAC (M4A)": ("m4a", ["-c:a", "aac"], "aac", True),
    "OGG Vorbis": ("ogg", ["-c:a", "libvorbis"], "libvorbis", True),
    "Opus": ("opus", ["-c:a", "libopus"], "libopus", True),
    "FLAC (lossless)": ("flac", ["-c:a", "flac"], "flac", False),
    "WAV (uncompressed)": ("wav", ["-c:a", "pcm_s16le"], "pcm_s16le", False),
}
BITRATES = ["64k", "96k", "128k", "160k", "192k", "256k", "320k"]


def run(p: dict, ctx: ToolContext) -> ToolResult:
    ctx.require_ffmpeg()
    ext, codec, enc, lossy = FORMATS[p["format"]]
    need_encoder(ctx, enc)
    args = ["-vn", "-map_metadata", "0", *codec] + (["-b:a", p["bitrate"]] if lossy else [])

    def one(f):
        info = probe(ctx.ffmpeg, f)  # type: ignore[arg-type]
        return [run_ffmpeg(ctx, f, args, ctx.output_dir / f"{safe_filename(f.stem)}.{ext}", info.duration)]

    return run_batch(as_paths(p["files"]), one, ctx, "Converting")


SPEC = ToolSpec(
    id="audio-converter", name="Audio Converter", category="Media", icon="music",
    description="Convert audio (or extract it from video) to MP3, AAC, OGG, Opus, FLAC or WAV.",
    keywords=("audio", "music", "mp3", "wav", "flac", "ogg", "aac", "opus", "bitrate", "extract", "ffmpeg"),
    accepts=AUDIO_EXTS + VIDEO_EXTS, needs_ffmpeg=True, batch=True, run=run, run_label="Convert audio",
    params=[
        Param("files", "Audio or video files", "files", filters=AUDIO_EXTS + VIDEO_EXTS),
        Param("format", "Output format", "choice", "MP3", choices=list(FORMATS)),
        Param("bitrate", "Bitrate", "choice", "192k", choices=BITRATES,
              show_if={"format": [k for k, v in FORMATS.items() if v[3]]}),
    ],
)
