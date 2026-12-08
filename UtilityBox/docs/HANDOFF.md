# UtilityBox handoff notes (for the auditor)

## Layout

- `app/core/` plain Python services (no Qt widgets): `tool_api` (the Tool contract), `tool_registry`, `job_manager` (the only Qt-threaded part), `file_manager` (atomic, never-overwrite output), `settings`, `history` (SQLite, names only), `recipes`, `platform_utils`.
- `app/tools/` one module per tool, each exposing `SPEC` (metadata, parameters, `run(params, ctx)`). `app/tools/__init__.py` lists them.
- `app/ui/` Qt UI. `pages/` one class per screen; `widgets/form.py` builds forms from `Param` lists; `context.py` holds shared services.
- `tests/` unit, integration, platform. `tests/helpers.py` has the FFmpeg skip marker.

## Rules the code follows

- A tool never writes over an existing file: `atomic_output` writes to a temp name and claims a free name (`name (1).ext`).
- One failing item in a batch does not stop the others (`run_batch`).
- Heavy work runs in `QThreadPool` jobs; FFmpeg detection runs in a thread.
- Duplicate handling and renamer never delete. Undo log for renames lives in the data folder.
- History stores file names and output paths only.
- FFmpeg is only detected, never downloaded or executed from the network.

## Things to check first

1. Real Windows run: `start.bat`, drag and drop, file dialogs, FFmpeg detection via `winget` install.
2. The Smart Drop dialog and Ctrl+K need real key and mouse events.
3. `FileList` relies on drop events reaching its widget; the inner list has `acceptDrops=False`. Confirm on Windows.
4. Cancel of a running FFmpeg job terminates the process; confirm no leftover temp files in the output folder.
5. PyInstaller / Inno Setup packaging is not written yet (Phase 7).

## Adding a tool

1. Write `app/tools/<category>/<name>.py` with a `run(p, ctx) -> ToolResult` and a `SPEC = ToolSpec(...)`.
2. Add the module path to `MODULES` in `app/tools/__init__.py`.
3. Add a test in `tests/unit/`.
