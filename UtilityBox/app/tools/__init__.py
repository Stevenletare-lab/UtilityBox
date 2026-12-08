"""Tool loading. To add a tool: create a module with a SPEC and add it to MODULES."""
from __future__ import annotations

from importlib import import_module

from ..core.tool_registry import ToolRegistry

MODULES = [
    "image.converter", "image.compressor", "image.resizer", "image.color_extractor",
    "documents.merger", "documents.splitter", "documents.compressor", "documents.image_to_pdf",
    "media.video_converter", "media.audio_converter", "media.video_to_gif",
    "developer.json_tool", "developer.base64_tool", "developer.hash_tool", "developer.text_diff",
    "files.batch_renamer", "files.duplicates", "files.folder_size",
    "everyday.qr_code", "everyday.unit_converter",
]


def load_all() -> ToolRegistry:
    reg = ToolRegistry()
    for m in MODULES:
        reg.register(import_module(f"{__name__}.{m}").SPEC)
    return reg
