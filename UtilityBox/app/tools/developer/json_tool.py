from __future__ import annotations

import json
from pathlib import Path

from ...core.tool_api import ItemResult, Param, ToolContext, ToolError, ToolResult, ToolSpec, as_paths

MAX_BYTES = 50_000_000
A_FORMAT, A_MINIFY, A_VALIDATE = "Format (pretty print)", "Minify", "Validate only"


def explain_error(text: str, e: json.JSONDecodeError) -> str:
    lines = text.splitlines() or [""]
    line = lines[min(e.lineno, len(lines)) - 1] if lines else ""
    shown = line if len(line) <= 120 else line[max(0, e.colno - 60): e.colno + 60]
    caret = " " * (min(e.colno, 60) - 1 if len(line) > 120 else e.colno - 1) + "^"
    return f"Invalid JSON: {e.msg} (line {e.lineno}, column {e.colno})\n\n{shown}\n{caret}"


def process(text: str, action: str, indent: str, sort_keys: bool) -> tuple[str, str]:
    """Returns (output text, status line). Raises ToolError with a readable message."""
    if not text.strip():
        raise ToolError("Paste some JSON or choose a file.")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ToolError(explain_error(text, e))
    except RecursionError:
        raise ToolError("JSON is nested too deeply.")
    kind = type(data).__name__
    if action == A_VALIDATE:
        return text, f"Valid JSON ({kind})"
    if action == A_MINIFY:
        return json.dumps(data, separators=(",", ":"), ensure_ascii=False, sort_keys=sort_keys), "Valid JSON, minified"
    ind = "\t" if indent == "Tab" else int(indent)
    return json.dumps(data, indent=ind, ensure_ascii=False, sort_keys=sort_keys), "Valid JSON, formatted"


def run(p: dict, ctx: ToolContext) -> ToolResult:
    text = p["text"] or ""
    files = as_paths(p.get("file"))
    if files:
        f = files[0]
        if f.stat().st_size > MAX_BYTES:
            raise ToolError("File is larger than 50 MB.")
        text = f.read_text(encoding="utf-8-sig", errors="replace")
    out, status = process(text, p["action"], p["indent"], bool(p["sort_keys"]))
    return ToolResult(items=[ItemResult("JSON", True, status)], message=status, text=out)


SPEC = ToolSpec(
    id="json-formatter", name="JSON Formatter & Validator", category="Developer", icon="braces",
    description="Pretty-print, minify and validate JSON with readable error positions.",
    keywords=("json", "format", "validate", "pretty", "minify", "lint", "parse"),
    accepts=("json",), run=run, run_label="Run",
    params=[
        Param("text", "JSON", "multiline", ""),
        Param("file", "…or load a file", "file", optional=True, filters=("json", "txt")),
        Param("action", "Action", "choice", A_FORMAT, choices=[A_FORMAT, A_MINIFY, A_VALIDATE]),
        Param("indent", "Indent", "choice", "2", choices=["2", "4", "Tab"], show_if={"action": A_FORMAT}),
        Param("sort_keys", "Sort keys", "bool", False, show_if={"action": [A_FORMAT, A_MINIFY]}),
    ],
)
