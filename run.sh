#!/usr/bin/env bash
# One command that runs the whole pipeline from saved raw data (offline).
# Usage:
#   ./run.sh                  full pipeline
#   ./run.sh --download       fetch missing raw snapshots once (network needed)
#   ./run.sh --sample 10      live download of 10 records per source into data/sample/
#   ./run.sh --stage figures  re-run from a late stage (validate | figures | publish)
# After changing a setting in config.yaml run ./run.sh (a few seconds): it recomputes
# everything from raw. Any earlier --stage name does the same.
set -euo pipefail
cd "$(dirname "$0")"

# "import src" fails when Python is too old or a package is missing (also for a .venv copied
# from another computer), and in that case .venv is built again.
if ! .venv/bin/python -c "import src" >/dev/null 2>&1; then
  python=""
  for candidate in python3 python3.14 python3.13 python3.12 python; do
    if "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 12))' >/dev/null 2>&1; then
      python="$candidate"
      break
    fi
  done
  if [ -z "$python" ]; then
    echo "ERROR: Python 3.12 or newer is needed (found: $(python3 --version 2>&1 || echo none))." >&2
    echo "Install it from https://www.python.org/downloads/ and run ./run.sh again." >&2
    exit 1
  fi
  echo "First-time setup: creating .venv and installing packages (needs internet, once)..."
  if ! { "$python" -m venv --clear .venv && .venv/bin/python -m pip install -r requirements.txt; }; then
    echo "ERROR: setup failed. Check the internet connection and run ./run.sh again." >&2
    exit 1
  fi
fi

exec .venv/bin/python -m src.pipeline "$@"
