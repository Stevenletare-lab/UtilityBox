"""Central list of tools. New tools = new module exposing SPEC(S) + one line in app/tools/__init__.py."""
from __future__ import annotations

from .tool_api import ToolSpec

CATEGORIES = ["Image", "Documents", "Media", "Developer", "Files", "Everyday"]
CATEGORY_ICONS = {"Image": "image", "Documents": "file-text", "Media": "film",
                  "Developer": "code", "Files": "folder", "Everyday": "sparkles"}


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if spec.id in self._tools:
            raise ValueError(f"Duplicate tool id: {spec.id}")
        if spec.category not in CATEGORIES:
            raise ValueError(f"Unknown category: {spec.category}")
        self._tools[spec.id] = spec

    def get(self, tool_id: str) -> ToolSpec | None:
        return self._tools.get(tool_id)

    def all(self) -> list[ToolSpec]:
        return list(self._tools.values())

    def by_category(self) -> dict[str, list[ToolSpec]]:
        out: dict[str, list[ToolSpec]] = {c: [] for c in CATEGORIES}
        for t in self._tools.values():
            out[t.category].append(t)
        return out

    def search(self, query: str) -> list[ToolSpec]:
        """Rank by name > keyword > description. Every word in the query must match somewhere."""
        words = query.lower().split()
        if not words:
            return self.all()
        scored: list[tuple[int, ToolSpec]] = []
        for t in self._tools.values():
            name, kw, desc = t.name.lower(), " ".join(t.keywords).lower(), t.description.lower()
            cat = t.category.lower()
            score = 0
            for w in words:
                if name.startswith(w):
                    score += 10
                elif w in name:
                    score += 6
                elif w in kw:
                    score += 4
                elif w in cat:
                    score += 2
                elif w in desc:
                    score += 1
                else:
                    score = -1
                    break
            if score > 0:
                scored.append((score, t))
        scored.sort(key=lambda x: (-x[0], x[1].name))
        return [t for _, t in scored]

    def for_extensions(self, exts: set[str]) -> list[ToolSpec]:
        """Tools that accept at least one of the given extensions (Smart Drop Zone)."""
        exts = {e.lower().lstrip(".") for e in exts}
        return [t for t in self._tools.values() if "*" in t.accepts or exts & set(t.accepts)]
