"""Raw-snapshot provenance: dated snapshots, sidecar metadata and an append-only MANIFEST.csv."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import pandas as pd

from .common import ROOT, date_tag, read_json, sha256_file, utc_stamp, write_json

PROVENANCE = "_provenance.json"


def _prov_path(cfg: dict[str, Any]) -> Path:
    return ROOT / cfg["paths"]["raw"] / PROVENANCE


def load_provenance(cfg: dict[str, Any]) -> dict[str, Any]:
    path = _prov_path(cfg)
    return read_json(path) if path.exists() else {}


def save_provenance(cfg: dict[str, Any], data: dict[str, Any]) -> None:
    write_json(_prov_path(cfg), data)


def raw_dir(cfg: dict[str, Any], source: str) -> Path:
    path = ROOT / cfg["paths"]["raw"] / source
    path.mkdir(parents=True, exist_ok=True)
    return path


def raw_latest(cfg: dict[str, Any], source: str, key: str, ext: str) -> Path | None:
    files = sorted(f for f in raw_dir(cfg, source).glob(f"{source}_{key}_*.{ext}") if " " not in f.name)
    return files[-1] if files else None


MANIFEST_FIELDS = ["file", "source", "source_url", "retrieved_at_utc", "sha256", "bytes", "rows", "notes"]


def _manifest_path(cfg: dict[str, Any]) -> Path:
    return ROOT / cfg["paths"]["raw"] / "MANIFEST.csv"


def _read_manifest(cfg: dict[str, Any]) -> list[dict[str, str]]:
    path = _manifest_path(cfg)
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _write_manifest(cfg: dict[str, Any], records: list[dict[str, Any]]) -> None:
    path = _manifest_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=MANIFEST_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(sorted(records, key=lambda r: r["file"]))


def save_raw(cfg: dict[str, Any], source: str, key: str, content: bytes, ext: str,
             url: str, notes: str = "") -> Path:
    """Persist a raw snapshot once; later calls return the existing dated file.

    This is the only place a MANIFEST.csv entry (and its SHA-256) is created.
    An entry that already exists is never replaced.
    """
    existing = raw_latest(cfg, source, key, ext)
    if existing is not None:
        return existing
    path = raw_dir(cfg, source) / f"{source}_{key}_{date_tag()}.{ext}"
    path.write_bytes(content)
    prov = load_provenance(cfg)
    rel = path.relative_to(ROOT).as_posix()
    meta = {
        "source": source,
        "source_url": url,
        "retrieved_at_utc": utc_stamp(),
        "rows": None,
        "notes": notes,
    }
    prov[rel] = meta
    save_provenance(cfg, prov)
    records = _read_manifest(cfg)
    if all(r["file"] != rel for r in records):
        records.append({**meta, "file": rel, "sha256": sha256_file(path), "bytes": path.stat().st_size, "rows": ""})
        _write_manifest(cfg, records)
    return path


def set_raw_rows(cfg: dict[str, Any], path: Path, rows: int, notes: str | None = None) -> None:
    """Fill in the row count of a new snapshot. Recorded counts and hashes are never changed."""
    prov = load_provenance(cfg)
    rel = path.relative_to(ROOT).as_posix()
    if rel in prov and prov[rel].get("rows") is None:
        prov[rel]["rows"] = int(rows)
        if notes is not None:
            prov[rel]["notes"] = notes
        save_provenance(cfg, prov)
    records = _read_manifest(cfg)
    for record in records:
        if record["file"] == rel and record["rows"] == "":
            record["rows"] = int(rows)
            if notes is not None:
                record["notes"] = notes
            _write_manifest(cfg, records)


def verify_manifest(cfg: dict[str, Any]) -> pd.DataFrame:
    """Re-hash every file listed in the committed manifest (raw is sacred)."""
    df = pd.read_csv(_manifest_path(cfg))
    df["actual_sha256"] = [sha256_file(ROOT / f) if (ROOT / f).exists() else "" for f in df["file"]]
    df["exists"] = [bool((ROOT / f).exists()) for f in df["file"]]
    df["hash_ok"] = df["sha256"] == df["actual_sha256"]
    return df
