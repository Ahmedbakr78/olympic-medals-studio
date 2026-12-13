#!/usr/bin/env bash
# Start the Olympic Medals Studio dashboard on the configured host/port. Stop it with Ctrl-C.
set -euo pipefail
cd "$(dirname "$0")"

if ! .venv/bin/python -c "import src" >/dev/null 2>&1; then
  echo "Virtual environment missing or incomplete. Run ./run.sh once first." >&2
  exit 1
fi

exec .venv/bin/python app/server.py
