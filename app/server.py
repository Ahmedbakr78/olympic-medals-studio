"""Flask server for the Olympic Medals Studio dashboard.

Serves the single-page app and the JSON/CSV/report/figure artefacts produced by
the pipeline. Read-only: no uploads, no personal data, no external calls.
"""
from __future__ import annotations

import json
import os
import re
import socket
import sys
from pathlib import Path

try:
    import yaml
    from flask import Flask, abort, jsonify, render_template, send_from_directory
except ImportError as error:
    raise SystemExit(f"ERROR: {error}. Run ./run.sh (Windows: run.bat) once, then start the dashboard "
                     "with .venv's Python.")

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "app"
DATA_DIR = APP_DIR / "data"
REPORTS_DIR = ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
FINAL_DIR = ROOT / "data" / "final"

with open(ROOT / "config.yaml", "r", encoding="utf-8") as fh:
    CONFIG = yaml.safe_load(fh)

app = Flask(__name__, static_folder="static", template_folder="templates")
app.config["JSON_SORT_KEYS"] = False
app.config["TEMPLATES_AUTO_RELOAD"] = True

SAFE_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")


def _safe_json(name: str) -> Path:
    if not SAFE_NAME.match(name) or not name.endswith(".json"):
        abort(400)
    path = DATA_DIR / name
    if not path.is_file():
        abort(404)
    return path


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/data/<name>")
def data(name: str):
    return send_from_directory(DATA_DIR, _safe_json(name).name, mimetype="application/json")


@app.get("/api/summary")
def summary():
    return jsonify(json.loads((DATA_DIR / "summary.json").read_text(encoding="utf-8")))


@app.get("/api/reports")
def reports():
    items = []
    for path in sorted(REPORTS_DIR.glob("*.md")):
        items.append({"file": path.name, "title": path.stem.replace("_", " ").title(),
                      "size": path.stat().st_size})
    return jsonify(items)


@app.get("/api/reports/<name>")
def report(name: str):
    if not SAFE_NAME.match(name) or not name.endswith(".md"):
        abort(400)
    path = REPORTS_DIR / name
    if not path.is_file():
        abort(404)
    return path.read_text(encoding="utf-8"), 200, {"Content-Type": "text/markdown; charset=utf-8"}


@app.get("/api/figures")
def figures():
    items = []
    for path in sorted(FIGURES_DIR.glob("*.png")):
        items.append({"file": path.name, "size": path.stat().st_size})
    return jsonify(items)


@app.get("/figures/<name>")
def figure(name: str):
    if not SAFE_NAME.match(name) or not name.endswith(".png"):
        abort(400)
    return send_from_directory(FIGURES_DIR, name, mimetype="image/png")


@app.get("/api/final")
def final_files():
    return jsonify(sorted(p.name for p in FINAL_DIR.glob("*") if p.is_file()))


@app.get("/api/final/<name>")
def final_file(name: str):
    if not SAFE_NAME.match(name):
        abort(400)
    path = FINAL_DIR / name
    if not path.is_file():
        abort(404)
    mimetype = "text/csv" if name.endswith(".csv") else "application/octet-stream"
    return send_from_directory(FINAL_DIR, name, mimetype=mimetype)


@app.get("/health")
def health():
    return jsonify({"status": "ok", "app": "olympic-medals-studio"})


def free_port(host: str, wanted: int, tries: int = 20) -> int | None:
    """The configured port, or the next one that is not in use."""
    for port in range(wanted, wanted + tries):
        with socket.socket() as probe:
            if os.name != "nt":  # ignore connections still closing from a previous run
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind((host, port))
            except OSError:
                continue
            return port
    return None


def main() -> None:
    if not (DATA_DIR / "summary.json").is_file():
        raise SystemExit("ERROR: app data is missing. Run ./run.sh (Windows: run.bat) once first.")
    host, wanted = CONFIG["app"]["host"], int(CONFIG["app"]["port"])
    port = free_port(host, wanted)
    if port is None:
        raise SystemExit(f"ERROR: ports {wanted}-{wanted + 19} are all busy. Change app.port in config.yaml.")
    if port != wanted:
        print(f"Port {wanted} is busy (is the dashboard already running?), using {port}.", file=sys.stderr)
    print(f"Dashboard: http://{host}:{port}   (stop with Ctrl-C)", file=sys.stderr, flush=True)
    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    main()
