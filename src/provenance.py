"""Raw-snapshot provenance: dated snapshots, sidecar metadata and MANIFEST.csv."""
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
    files = sorted(raw_dir(cfg, source).glob(f"{source}_{key}_*.{ext}"))
    return files[-1] if files else None


def save_raw(cfg: dict[str, Any], source: str, key: str, content: bytes, ext: str,
             url: str, notes: str = "") -> Path:
    """Persist a raw snapshot once; later calls return the existing dated file."""
    existing = raw_latest(cfg, source, key, ext)
    if existing is not None:
        return existing
    path = raw_dir(cfg, source) / f"{source}_{key}_{date_tag()}.{ext}"
    path.write_bytes(content)
    prov = load_provenance(cfg)
    rel = str(path.relative_to(ROOT))
    prov[rel] = {
        "source": source,
        "source_url": url,
        "retrieved_at_utc": utc_stamp(),
        "rows": None,
        "notes": notes,
    }
    save_provenance(cfg, prov)
    return path


def set_raw_rows(cfg: dict[str, Any], path: Path, rows: int, notes: str | None = None) -> None:
    prov = load_provenance(cfg)
    rel = str(path.relative_to(ROOT))
    if rel in prov:
        prov[rel]["rows"] = int(rows)
        if notes is not None:
            prov[rel]["notes"] = notes
        save_provenance(cfg, prov)


def write_manifest(cfg: dict[str, Any]) -> pd.DataFrame:
    prov = load_provenance(cfg)
    records = []
    for rel, meta in sorted(prov.items()):
        path = ROOT / rel
        if not path.exists():
            continue
        records.append({
            "file": rel,
            "source": meta.get("source", ""),
            "source_url": meta.get("source_url", ""),
            "retrieved_at_utc": meta.get("retrieved_at_utc", ""),
            "sha256": sha256_file(path),
            "bytes": path.stat().st_size,
            "rows": meta.get("rows"),
            "notes": meta.get("notes", ""),
        })
    df = pd.DataFrame(records, columns=["file", "source", "source_url", "retrieved_at_utc",
                                        "sha256", "bytes", "rows", "notes"])
    out = ROOT / cfg["paths"]["raw"] / "MANIFEST.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False, quoting=csv.QUOTE_MINIMAL)
    return df


def verify_manifest(cfg: dict[str, Any]) -> pd.DataFrame:
    """Re-hash every manifest file and report mismatches (raw is sacred)."""
    manifest = ROOT / cfg["paths"]["raw"] / "MANIFEST.csv"
    df = pd.read_csv(manifest)
    df["actual_sha256"] = [sha256_file(ROOT / f) if (ROOT / f).exists() else "" for f in df["file"]]
    df["exists"] = [bool((ROOT / f).exists()) for f in df["file"]]
    df["hash_ok"] = df["sha256"] == df["actual_sha256"]
    return df
