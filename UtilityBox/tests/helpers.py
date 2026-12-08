from app.core import platform_utils as pu
import pytest


def ffmpeg_path():
    info = pu.detect_ffmpeg()
    return info.path if info else None


requires_ffmpeg = pytest.mark.skipif(ffmpeg_path() is None, reason="FFmpeg not installed on this machine")
