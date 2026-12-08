"""Workflow recipes: an ordered chain of image steps applied to every input file.

Steps come from a fixed library (no free-form code), so every recipe can be validated before it runs."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from ..core.file_manager import temp_workdir
from ..core.tool_api import ItemResult, ToolContext, ToolError, ToolResult
from ..tools.image import compressor, converter, resizer
from ..tools.image._imgutil import FORMAT_EXT, IN_EXTS

RUNNERS = {"image-resizer": resizer.run, "image-converter": converter.run, "image-compressor": compressor.run}
SPECS = {"image-resizer": resizer.SPEC, "image-converter": converter.SPEC, "image-compressor": compressor.SPEC}

STEP_LIBRARY: dict[str, tuple[str, dict]] = {
    "Shrink to max 1920 px wide": ("image-resizer", {"mode": "Pixels", "preset": "Custom", "width": 1920, "height": 0,
                                                     "lock": True, "percent": 50, "format": "Same as original",
                                                     "quality": 90, "max_only": True}),
    "Resize to 50%": ("image-resizer", {"mode": "Percent", "preset": "Custom", "width": 0, "height": 0,
                                        "lock": True, "percent": 50, "format": "Same as original", "quality": 90}),
    "Convert to WEBP": ("image-converter", {"format": "WEBP", "quality": 90, "keep_metadata": False}),
    "Convert to JPG": ("image-converter", {"format": "JPG", "quality": 90, "keep_metadata": False}),
    "Compress (quality 80)": ("image-compressor", {"format": "Keep original format", "quality": 80,
                                                   "reduce_colors": False, "strip_metadata": True}),
    "Compress (quality 60)": ("image-compressor", {"format": "Keep original format", "quality": 60,
                                                   "reduce_colors": False, "strip_metadata": True}),
}


def norm_ext(ext: str) -> str:
    return {"jpeg": "jpg", "jfif": "jpg", "tif": "tiff"}.get(ext.lower(), ext.lower())


def output_ext(tool_id: str, params: dict, in_ext: str) -> str:
    if tool_id == "image-converter":
        return FORMAT_EXT[params["format"]]
    if tool_id == "image-resizer" and params["format"] != "Same as original":
        return params["format"].lower()
    if tool_id == "image-compressor" and params["format"] != "Keep original format":
        return params["format"].lower()
    return "png" if in_ext == "gif" else in_ext


def validate(labels: list[str], input_exts: set[str]) -> list[str]:
    """Return human-readable problems; an empty list means the recipe can run."""
    errors: list[str] = []
    if not labels:
        return ["Add at least one step."]
    bad = {e for e in input_exts if norm_ext(e) not in IN_EXTS}
    if bad:
        return errors + ["Unsupported input type: " + ", ".join(sorted(bad))]
    current = {norm_ext(e) for e in input_exts}
    for n, label in enumerate(labels, 1):
        tool_id, params = STEP_LIBRARY[label]
        accepts = SPECS[tool_id].accepts
        if not current <= set(accepts) and not (current & set(accepts)):
            errors.append(f"Step {n} ({label}) cannot accept the previous output.")
        current = {output_ext(tool_id, params, e) for e in current}
    return errors


def run_recipe(files: list[Path], labels: list[str], output_dir: Path, ctx: ToolContext) -> ToolResult:
    items: list[ItemResult] = []
    total = len(files) * len(labels)
    done = 0
    with temp_workdir() as td:
        for f in files:
            cur = f
            ok = True
            for n, label in enumerate(labels):
                ctx.check_cancel()
                tool_id, params = STEP_LIBRARY[label]
                last = n == len(labels) - 1
                sub = ToolContext(Path(output_dir) if last else td, ctx.ffmpeg, cancel=ctx.cancel,
                                  progress=lambda fr, m: None)
                ctx.progress(done / total, f"{f.name}: {label}")
                try:
                    if params.get("max_only") and _narrower_than(cur, params["width"]):
                        # never upscale: an image already within the limit passes through unchanged
                        res = _pass_through(cur, sub)
                    else:
                        res = RUNNERS[tool_id]({**{k: v for k, v in params.items() if k != "max_only"},
                                                "files": [cur]}, sub)
                except ToolError as e:
                    items.append(ItemResult(f.name, False, f"{label}: {e}"))
                    ok = False
                    break
                if res.failed or not res.outputs:
                    msg = res.failed[0].message if res.failed else "no output produced"
                    items.append(ItemResult(f.name, False, f"{label}: {msg}"))
                    ok = False
                    break
                cur = res.outputs[0]
                done += 1
            if ok:
                items.append(ItemResult(f.name, True, " → ".join(labels), [cur]))
    ctx.progress(1.0, "Done")
    n_ok = sum(1 for i in items if i.ok)
    return ToolResult(items=items, message=f"{n_ok} of {len(files)} file(s) processed")


def _narrower_than(path: Path, width: int) -> bool:
    from PIL import Image
    with Image.open(path) as im:
        return im.width <= width


def _pass_through(src: Path, ctx: ToolContext) -> ToolResult:
    import shutil
    from ..core.file_manager import atomic_output
    with atomic_output(ctx.output_dir / src.name) as o:
        shutil.copyfile(src, o.tmp)
    return ToolResult(items=[ItemResult(src.name, True, "already within limit", [o.final])])


def save_recipe(path: Path, name: str, labels: list[str]) -> None:
    unknown = [l for l in labels if l not in STEP_LIBRARY]
    if unknown:
        raise ValueError("Unknown steps in recipe: " + ", ".join(unknown))
    path.write_text(json.dumps({"format": "utilitybox-recipe", "version": 1, "name": name, "steps": labels},
                               indent=2, ensure_ascii=False), encoding="utf-8")


def load_recipe(path: Path) -> tuple[str, list[str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("format") != "utilitybox-recipe" or not isinstance(data.get("steps"), list):
        raise ValueError("This file is not a UtilityBox recipe.")
    steps = [s for s in data["steps"] if isinstance(s, str) and s in STEP_LIBRARY]
    if len(steps) != len(data["steps"]):
        raise ValueError("The recipe uses steps this version does not know.")
    return str(data.get("name", "Recipe")), steps
