from __future__ import annotations

import hashlib
from pathlib import Path

from ...core.tool_api import ItemResult, Param, Table, ToolContext, ToolError, ToolResult, ToolSpec, as_paths

ALGOS = {
    "SHA-256": "sha256", "SHA-512": "sha512", "SHA-384": "sha384", "SHA-224": "sha224",
    "SHA3-256": "sha3_256", "SHA3-512": "sha3_512", "BLAKE2b": "blake2b",
    "SHA-1 (legacy, not secure)": "sha1", "MD5 (legacy, not secure)": "md5",
}
ALL = "All algorithms"
CHUNK = 1024 * 1024


def hash_bytes(data: bytes, algo: str) -> str:
    return hashlib.new(algo, data).hexdigest()


def hash_file(path: Path, algos: list[str], ctx: ToolContext | None = None) -> dict[str, str]:
    hs = {a: hashlib.new(a) for a in algos}
    total = path.stat().st_size or 1
    done = 0
    with open(path, "rb") as fh:
        while chunk := fh.read(CHUNK):
            if ctx:
                ctx.check_cancel()
                done += len(chunk)
                ctx.progress(done / total, f"Hashing {path.name}")
            for h in hs.values():
                h.update(chunk)
    return {a: h.hexdigest() for a, h in hs.items()}


def run(p: dict, ctx: ToolContext) -> ToolResult:
    labels = list(ALGOS) if p["algorithm"] == ALL else [p["algorithm"]]
    algos = [ALGOS[l] for l in labels]
    rows, items = [], []
    expected = (p["expected"] or "").strip().lower().replace(" ", "")
    if p["source"] == "Text":
        data = (p["text"] or "").encode("utf-8")
        results = {a: hash_bytes(data, a) for a in algos}
        subjects = [("(text)", results)]
    else:
        files = as_paths(p["files"])
        if not files:
            raise ToolError("Add at least one file.")
        subjects = []
        for f in files:
            ctx.check_cancel()
            try:
                subjects.append((f.name, hash_file(f, algos, ctx)))
            except OSError as e:
                items.append(ItemResult(f.name, False, f"Cannot read file: {e.strerror or e}"))
    lines = []
    for name, res in subjects:
        for label, algo in zip(labels, algos):
            digest = res[algo]
            note = ""
            if expected:
                note = "MATCH" if digest == expected else ""
            rows.append([name, label, digest, note])
            lines.append(f"{label}: {digest}")
        items.append(ItemResult(name, True))
    msg = "Done"
    if expected:
        hit = any(r[3] == "MATCH" for r in rows)
        msg = "Expected hash MATCHES" if hit else "Expected hash does NOT match any computed value"
    return ToolResult(items=items, message=msg, text="\n".join(lines),
                      tables=[Table("Hashes", ["Input", "Algorithm", "Digest", "Check"], rows)])


SPEC = ToolSpec(
    id="hash-generator", name="Hash Generator", category="Developer", icon="hash",
    description="SHA-256, SHA-512, SHA-3, BLAKE2b, plus legacy SHA-1 and MD5, for text and files.",
    keywords=("hash", "sha256", "sha512", "sha1", "md5", "checksum", "digest", "blake2", "verify"),
    run=run, run_label="Compute hash", batch=True,
    params=[
        Param("source", "Input", "choice", "Text", choices=["Text", "Files"]),
        Param("text", "Text", "multiline", "", show_if={"source": "Text"}),
        Param("files", "Files", "files", show_if={"source": "Files"}),
        Param("algorithm", "Algorithm", "choice", "SHA-256", choices=[*ALGOS, ALL]),
        Param("expected", "Expected hash (optional, to verify)", "text", ""),
    ],
)
