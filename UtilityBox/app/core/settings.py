"""JSON settings with atomic saves. Plain Python, no Qt."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any, Callable

from . import platform_utils as pu

DEFAULTS: dict[str, Any] = {
    "theme": "system",          # system | light | dark
    "output_dir": "",           # "" = default folder
    "ffmpeg_path": "",
    "history_enabled": True,
    "favorites": [],
    "recent_tools": [],
}
MAX_RECENT = 8


class Settings:
    def __init__(self, path: Path | None = None):
        self.path = path or (pu.config_dir() / "settings.json")
        self._data: dict[str, Any] = dict(DEFAULTS)
        self._lock = threading.Lock()
        self._subs: list[Callable[[str], None]] = []
        self.load()

    def load(self) -> None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self._data.update({k: v for k, v in raw.items() if k in DEFAULTS})
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            # corrupted file: keep defaults, keep the bad file for the user
            try:
                self.path.replace(self.path.with_suffix(".json.bad"))
            except OSError:
                pass
        if self._data["theme"] not in ("system", "light", "dark"):
            self._data["theme"] = "system"

    def save(self) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(self._data, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.path)

    def get(self, key: str) -> Any:
        return self._data[key]

    def set(self, key: str, value: Any) -> None:
        if key not in DEFAULTS:
            raise KeyError(key)
        self._data[key] = value
        self.save()
        for fn in list(self._subs):
            fn(key)

    def subscribe(self, fn: Callable[[str], None]) -> None:
        self._subs.append(fn)

    # --- conveniences ---
    @property
    def output_dir(self) -> Path:
        v = self._data["output_dir"]
        return Path(v) if v else pu.default_output_dir()

    def is_favorite(self, tool_id: str) -> bool:
        return tool_id in self._data["favorites"]

    def toggle_favorite(self, tool_id: str) -> bool:
        favs = list(self._data["favorites"])
        if tool_id in favs:
            favs.remove(tool_id)
        else:
            favs.append(tool_id)
        self.set("favorites", favs)
        return tool_id in favs

    def touch_recent(self, tool_id: str) -> None:
        rec = [t for t in self._data["recent_tools"] if t != tool_id]
        rec.insert(0, tool_id)
        self.set("recent_tools", rec[:MAX_RECENT])
