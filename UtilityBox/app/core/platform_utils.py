"""Platform-specific behaviour: user directories, FFmpeg detection, opening paths."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

APP_DIR_NAME = "UtilityBox"


def is_windows() -> bool:
    return sys.platform.startswith("win")


def is_macos() -> bool:
    return sys.platform == "darwin"


def _home_override() -> Path | None:
    v = os.environ.get("UTILITYBOX_HOME")  # used by tests and portable setups
    return Path(v) if v else None


def config_dir() -> Path:
    if (o := _home_override()):
        return o / "config"
    if is_windows():
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
        return base / APP_DIR_NAME
    if is_macos():
        return Path.home() / "Library" / "Application Support" / APP_DIR_NAME
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "utilitybox"


def data_dir() -> Path:
    if (o := _home_override()):
        return o / "data"
    if is_windows():
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return base / APP_DIR_NAME
    if is_macos():
        return Path.home() / "Library" / "Application Support" / APP_DIR_NAME
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "utilitybox"


def cache_dir() -> Path:
    if (o := _home_override()):
        return o / "cache"
    if is_windows():
        return data_dir() / "Cache"
    if is_macos():
        return Path.home() / "Library" / "Caches" / APP_DIR_NAME
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "utilitybox"


def default_output_dir() -> Path:
    if (o := _home_override()):
        return o / "output"
    docs = Path.home() / "Documents"
    return (docs if docs.is_dir() else Path.home()) / APP_DIR_NAME


def desktop_info() -> dict[str, str]:
    """Best-effort description of the running desktop, for diagnostics."""
    import platform

    return {
        "os": platform.platform(),
        "desktop": os.environ.get("XDG_CURRENT_DESKTOP", "") or ("Windows" if is_windows() else "unknown"),
        "session": os.environ.get("XDG_SESSION_TYPE", "") or ("n/a" if is_windows() else "unknown"),
        "python": platform.python_version(),
    }


# ---------- FFmpeg ----------

@dataclass(frozen=True)
class FFmpegInfo:
    path: str
    version: str


def _bundled_candidates() -> list[Path]:
    exe = "ffmpeg.exe" if is_windows() else "ffmpeg"
    roots = [Path(sys.executable).parent, Path(__file__).resolve().parents[2]]
    return [r / "bin" / exe for r in roots] + [r / exe for r in roots]


def _run_version(path: str) -> str | None:
    try:
        flags = subprocess.CREATE_NO_WINDOW if is_windows() else 0  # type: ignore[attr-defined]
        r = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=10,
                           errors="replace", creationflags=flags)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    m = re.search(r"version\s+(\S+)", r.stdout.splitlines()[0] if r.stdout else "")
    return m.group(1) if m else "unknown"


def detect_ffmpeg(custom_path: str = "") -> FFmpegInfo | None:
    """Look for FFmpeg: user-chosen path first, then a copy shipped next to the app, then PATH.
    Never downloads or installs anything."""
    cands: list[str] = []
    if custom_path:
        cands.append(custom_path)
    cands += [str(p) for p in _bundled_candidates() if p.is_file()]
    if (w := shutil.which("ffmpeg")):
        cands.append(w)
    for c in cands:
        if (v := _run_version(c)):
            return FFmpegInfo(c, v)
    return None


@lru_cache(maxsize=8)
def ffmpeg_encoders(path: str) -> frozenset[str]:
    try:
        flags = subprocess.CREATE_NO_WINDOW if is_windows() else 0  # type: ignore[attr-defined]
        r = subprocess.run([path, "-hide_banner", "-encoders"], capture_output=True, text=True,
                           timeout=15, errors="replace", creationflags=flags)
    except (OSError, subprocess.SubprocessError):
        return frozenset()
    names = set()
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2 and re.fullmatch(r"[VASFXBD.]{6}", parts[0]):
            names.add(parts[1])
    return frozenset(names)


def ffmpeg_install_hint() -> str:
    if is_windows():
        return ("Install FFmpeg, then restart UtilityBox. Easiest: open Windows Terminal and run "
                "'winget install Gyan.FFmpeg'. Or download a build from ffmpeg.org, unzip it, and set the "
                "path to ffmpeg.exe in Settings.")
    if is_macos():
        return "Install FFmpeg with Homebrew: 'brew install ffmpeg', then restart UtilityBox."
    return ("Install FFmpeg with your package manager, then restart UtilityBox. "
            "Debian/Ubuntu/Mint: sudo apt install ffmpeg | Fedora: sudo dnf install ffmpeg-free "
            "(full codecs need RPM Fusion) | Arch/EndeavourOS: sudo pacman -S ffmpeg | "
            "openSUSE: sudo zypper install ffmpeg. Or set a custom path in Settings.")


# ---------- opening paths ----------

def open_path(path: Path) -> bool:
    """Open a file or folder in the system file manager / default app. No shell involved."""
    try:
        if is_windows():
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif is_macos():
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False
