from __future__ import annotations

import difflib
import html

from ...core.tool_api import ItemResult, Param, ToolContext, ToolError, ToolResult, ToolSpec, as_paths

MAX_SHOWN = 5000
MAX_BYTES = 30_000_000
CTX_LINES = {"Show all lines": None, "3 lines of context": 3, "Changes only": 0}


def _read(path) -> str:
    if path.stat().st_size > MAX_BYTES:
        raise ToolError(f"{path.name} is larger than 30 MB.")
    return path.read_text(encoding="utf-8-sig", errors="replace")


def diff_lines(a: list[str], b: list[str], ignore_ws: bool, ctx: ToolContext | None = None):
    """Yield (tag, a_line, b_line): tag in equal/add/del/chg. Pairs replaced lines as 'chg'."""
    ka = [" ".join(x.split()) for x in a] if ignore_ws else a
    kb = [" ".join(x.split()) for x in b] if ignore_ws else b
    sm = difflib.SequenceMatcher(None, ka, kb, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if ctx:
            ctx.check_cancel()
        if tag == "equal":
            for x, y in zip(a[i1:i2], b[j1:j2]):
                yield "equal", x, y
        elif tag == "delete":
            for x in a[i1:i2]:
                yield "del", x, None
        elif tag == "insert":
            for y in b[j1:j2]:
                yield "add", None, y
        else:
            n = min(i2 - i1, j2 - j1)
            for k in range(n):
                yield "chg", a[i1 + k], b[j1 + k]
            for x in a[i1 + n:i2]:
                yield "del", x, None
            for y in b[j1 + n:j2]:
                yield "add", None, y


def run(p: dict, ctx: ToolContext) -> ToolResult:
    lf, rf = as_paths(p.get("left_file")), as_paths(p.get("right_file"))
    left = _read(lf[0]) if lf else (p["left"] or "")
    right = _read(rf[0]) if rf else (p["right"] or "")
    a, b = left.splitlines(), right.splitlines()
    rows = list(diff_lines(a, b, bool(p["ignore_ws"]), ctx))
    adds = sum(1 for t, *_ in rows if t == "add")
    dels = sum(1 for t, *_ in rows if t == "del")
    chgs = sum(1 for t, *_ in rows if t == "chg")
    summary = ("Texts are identical" if not (adds or dels or chgs)
               else f"{adds} added, {dels} removed, {chgs} changed")
    # build numbered rows, then apply context filter
    numbered, i, j = [], 0, 0
    for t, x, y in rows:
        if t != "add":
            i += 1
        if t != "del":
            j += 1
        numbered.append((t, x, y, i if t != "add" else None, j if t != "del" else None))
    keep = CTX_LINES[p["context"]]
    if keep is not None:
        flags = [t != "equal" for t, *_ in numbered]
        near = [False] * len(flags)
        for idx, f in enumerate(flags):
            if f:
                for k in range(max(0, idx - keep), min(len(flags), idx + keep + 1)):
                    near[k] = True
        numbered = [r for r, n in zip(numbered, near) if n]
    colors = {"add": "#1a7f37", "del": "#cf222e", "chg": "#9a6700"}
    bgs = {"add": "rgba(46,160,67,.18)", "del": "rgba(248,81,73,.18)", "chg": "rgba(210,153,34,.20)"}
    out = ["<pre style='font-family:monospace; margin:0'>"]
    shown = 0
    for t, x, y, ln, rn in numbered:
        if t == "equal":
            out.append(f"<span style='color:gray'>{ln:>6} {rn:>6}   </span>{html.escape(x or '')}")
        else:
            if shown >= MAX_SHOWN:
                out.append(f"<i>… output truncated after {MAX_SHOWN} changed lines …</i>")
                break
            shown += 1
            if t in ("del", "chg"):
                out.append(f"<span style='background:{bgs['del' if t == 'del' else 'chg']};color:{colors['del' if t == 'del' else 'chg']}'>"
                           f"{ln:>6} {'':>6} − {html.escape(x or '')}</span>")
            if t in ("add", "chg"):
                out.append(f"<span style='background:{bgs['add']};color:{colors['add']}'>"
                           f"{'':>6} {rn:>6} + {html.escape(y or '')}</span>")
    out.append("</pre>")
    return ToolResult(items=[ItemResult("Diff", True, summary)], message=summary, html="\n".join(out))


SPEC = ToolSpec(
    id="text-diff", name="Text Diff", category="Developer", icon="git-compare",
    description="Compare two texts or files line by line. Additions, deletions and changes are highlighted.",
    keywords=("diff", "compare", "difference", "text", "file", "changes", "merge"),
    accepts=("txt", "md", "json", "csv", "py", "js", "html", "xml", "log"), run=run, run_label="Compare",
    params=[
        Param("left", "Original", "multiline", ""),
        Param("left_file", "…or original file", "file", optional=True),
        Param("right", "Changed", "multiline", ""),
        Param("right_file", "…or changed file", "file", optional=True),
        Param("ignore_ws", "Ignore whitespace differences", "bool", False),
        Param("context", "Show", "choice", "Show all lines", choices=list(CTX_LINES)),
    ],
)
