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

if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi

exec .venv/bin/python -m src.pipeline "$@"
