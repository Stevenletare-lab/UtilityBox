#!/usr/bin/env sh
# UtilityBox launcher for Linux and macOS. Creates a virtual environment on first run.
# If this file is not executable after download: chmod +x start.sh
cd "$(dirname "$0")" || exit 1
PY="${PYTHON:-python3}"
if ! command -v "$PY" >/dev/null 2>&1; then
    echo "Python 3.10 or newer is required (set PYTHON=/path/to/python to choose one)." >&2
    exit 1
fi
if [ ! -x .venv/bin/python ]; then
    echo "Creating virtual environment..."
    "$PY" -m venv .venv || { echo "Could not create the virtual environment." >&2; exit 1; }
fi
.venv/bin/python -m pip install -q -r requirements.txt || { echo "Dependency installation failed." >&2; exit 1; }
exec .venv/bin/python -m app.main
