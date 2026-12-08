from __future__ import annotations

import base64
import binascii
import re

from ...core.file_manager import atomic_output, safe_filename
from ...core.tool_api import ItemResult, Param, ToolContext, ToolError, ToolResult, ToolSpec, as_paths

MAX_TEXT_SHOWN = 200_000
MAX_FILE = 200_000_000


def encode_bytes(data: bytes, urlsafe: bool) -> str:
    return (base64.urlsafe_b64encode if urlsafe else base64.b64encode)(data).decode("ascii")


def decode_text(text: str, urlsafe: bool) -> bytes:
    s = re.sub(r"\s+", "", text)
    if not s:
        raise ToolError("Nothing to decode.")
    try:
        if urlsafe:
            return base64.urlsafe_b64decode(s)  # lenient about alphabet; padding still checked below
        return base64.b64decode(s, validate=True)
    except binascii.Error as e:
        raise ToolError(f"Not valid Base64: {e}. Check for missing padding ('=') or stray characters.")


def run(p: dict, ctx: ToolContext) -> ToolResult:
    encode = p["mode"] == "Encode"
    urlsafe = bool(p["urlsafe"])
    if p["source"] == "Text":
        text = p["text"] or ""
        if encode:
            out = encode_bytes(text.encode("utf-8"), urlsafe)
            return ToolResult(items=[ItemResult("Base64", True)], message="Encoded", text=out)
        raw = decode_text(text, urlsafe)
        try:
            return ToolResult(items=[ItemResult("Text", True)], message="Decoded as UTF-8 text", text=raw.decode("utf-8"))
        except UnicodeDecodeError:
            with atomic_output(ctx.output_dir / "decoded.bin") as o:
                o.tmp.write_bytes(raw)
            return ToolResult(items=[ItemResult("decoded.bin", True, "Binary data saved to a file", [o.final])],
                              message="Decoded data is not text; saved as a file")
    files = as_paths(p["file"])
    if not files:
        raise ToolError("Choose a file first.")
    f = files[0]
    if f.stat().st_size > MAX_FILE:
        raise ToolError("File is larger than 200 MB.")
    if encode:
        out = encode_bytes(f.read_bytes(), urlsafe)
        with atomic_output(ctx.output_dir / f"{safe_filename(f.name)}.b64.txt") as o:
            o.tmp.write_text(out, encoding="ascii")
        preview = out[:300] + ("…" if len(out) > 300 else "")
        return ToolResult(items=[ItemResult(f.name, True, f"{len(out)} characters", [o.final])],
                          message="Encoded file saved", text=preview)
    raw = decode_text(f.read_text(encoding="ascii", errors="replace"), urlsafe)
    stem = f.name[:-8] if f.name.endswith(".b64.txt") else f.stem
    with atomic_output(ctx.output_dir / (safe_filename(stem) + ("" if "." in stem else ".bin"))) as o:
        o.tmp.write_bytes(raw)
    return ToolResult(items=[ItemResult(f.name, True, f"{len(raw)} bytes", [o.final])], message="Decoded file saved")


SPEC = ToolSpec(
    id="base64", name="Base64 Encoder / Decoder", category="Developer", icon="binary",
    description="Encode or decode Base64 for text or files, with clear errors on malformed input.",
    keywords=("base64", "encode", "decode", "b64", "binary", "text"),
    run=run, run_label="Run",
    params=[
        Param("mode", "Mode", "choice", "Encode", choices=["Encode", "Decode"]),
        Param("source", "Input", "choice", "Text", choices=["Text", "File"]),
        Param("text", "Text", "multiline", "", show_if={"source": "Text"}),
        Param("file", "File", "file", show_if={"source": "File"}),
        Param("urlsafe", "URL-safe alphabet (- and _)", "bool", False),
    ],
)
