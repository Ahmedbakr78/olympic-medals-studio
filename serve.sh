#!/usr/bin/env bash
# Start the Olympic Medals Studio dashboard on the configured host/port.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x .venv/bin/python ]; then
  echo "Virtual environment missing. Run ./run.sh once first." >&2
  exit 1
fi
if [ ! -f app/data/summary.json ]; then
  echo "App data missing. Run ./run.sh once first." >&2
  exit 1
fi

exec .venv/bin/python app/server.py
