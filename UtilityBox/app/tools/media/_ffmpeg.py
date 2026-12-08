"""FFmpeg runner: argument lists only (no shell), progress parsing, cancellation, safe output."""
from __future__ import annotations

import re
import subprocess
import threading
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from ...core import platform_utils as pu
from ...core.file_manager import atomic_output
from ...core.tool_api import Cancelled, ToolContext, ToolError

VIDEO_EXTS = ("mp4", "mkv", "mov", "avi", "webm", "flv", "wmv", "m4v", "mpg", "mpeg", "3gp", "ts")
AUDIO_EXTS = ("mp3", "wav", "flac", "ogg", "m4a", "aac", "wma", "opus", "aiff", "aif")
_FLAGS = subprocess.CREATE_NO_WINDOW if pu.is_windows() else 0  # type: ignore[attr-defined]


@dataclass
class MediaInfo:
    duration: float = 0.0
    width: int = 0
    height: int = 0
    fps: float = 0.0
    has_video: bool = False
    has_audio: bool = False


def probe(ffmpeg: str, path: Path) -> MediaInfo:
    """Read basic stream info by parsing `ffmpeg -i` output (works without ffprobe)."""
    try:
        r = subprocess.run([ffmpeg, "-hide_banner", "-i", str(path.resolve())], capture_output=True, text=True,
                           errors="replace", timeout=30, creationflags=_FLAGS)
    except (OSError, subprocess.SubprocessError) as e:
        raise ToolError(f"Could not run FFmpeg: {e}")
    text = r.stderr
    info = MediaInfo()
    if (m := re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", text)):
        info.duration = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
    if (m := re.search(r"Stream #[^\n]*Video:[^\n]*?,\s*(\d{2,5})x(\d{2,5})", text)):
        info.has_video, info.width, info.height = True, int(m[1]), int(m[2])
    if (m := re.search(r"Stream #[^\n]*Video:[^\n]*?([\d.]+) fps", text)):
        info.fps = float(m[1])
    info.has_audio = bool(re.search(r"Stream #[^\n]*Audio:", text))
    if not info.has_video and not info.has_audio:
        raise ToolError(f"{path.name} does not look like a media file FFmpeg can read.")
    return info


def run_ffmpeg(ctx: ToolContext, src: Path, args: list[str], dest: Path, duration: float = 0.0) -> Path:
    """Run `ffmpeg -i src <args> dest`. dest is only a *wanted* name: output is written atomically to a
    free name. Returns the final path. Raises ToolError / Cancelled."""
    ff = ctx.require_ffmpeg()
    with atomic_output(dest) as o:
        cmd = [ff, "-hide_banner", "-nostdin", "-y", "-i", str(src.resolve()), *args,
               "-progress", "pipe:1", "-nostats", str(o.tmp)]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                errors="replace", creationflags=_FLAGS)
        tail: deque[str] = deque(maxlen=40)
        done = threading.Event()

        def drain():
            for line in proc.stderr:  # type: ignore[union-attr]
                tail.append(line.rstrip())

        def watch():
            while not done.is_set():
                if ctx.cancel.wait(0.2):
                    if proc.poll() is None:
                        proc.terminate()
                    return

        threading.Thread(target=drain, daemon=True).start()
        threading.Thread(target=watch, daemon=True).start()
        try:
            for line in proc.stdout:  # type: ignore[union-attr]
                if line.startswith("out_time=") and duration > 0:
                    m = re.match(r"out_time=(\d+):(\d+):(\d+(?:\.\d+)?)", line)
                    if m:
                        t = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
                        ctx.progress(min(t / duration, 0.99), f"{src.name}: {t / duration * 100:.0f}%")
            rc = proc.wait()
        finally:
            done.set()
            if proc.poll() is None:
                proc.kill()
        if ctx.cancel.is_set():
            raise Cancelled()
        if rc != 0:
            err = [l for l in tail if l.strip()][-6:]
            raise ToolError(f"FFmpeg failed on {src.name}: " + " | ".join(err))
    return o.final


def need_encoder(ctx: ToolContext, *encoders: str) -> None:
    have = pu.ffmpeg_encoders(ctx.require_ffmpeg())
    for e in encoders:
        if have and e not in have:
            raise ToolError(f"Your FFmpeg build has no '{e}' encoder. Install a full FFmpeg build (see Settings).")
