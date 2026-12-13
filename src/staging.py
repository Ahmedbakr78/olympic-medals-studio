"""All-or-nothing publishing: outputs are built in a temporary folder and moved into place at the end.

If a gate fails or anything raises, the temporary folder is deleted and no output file changes.
"""
from __future__ import annotations

import copy
import filecmp
import os
import shutil
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .common import ROOT

STAGED_PATHS = ("interim", "rejected", "final", "reports", "figures", "app_data")


def _replace(source: Path, target: Path) -> None:
    for attempt in range(5):
        try:
            os.replace(source, target)
            return
        except PermissionError:  # Windows: the file is open in another program
            if attempt == 4:
                raise
            time.sleep(0.5)


def _publish(staging: Path, root: Path) -> None:
    """Move every changed file into place; each file is replaced in one step."""
    for source in sorted(p for p in staging.rglob("*") if p.is_file()):
        target = root / source.relative_to(staging)
        if target.is_file() and filecmp.cmp(source, target, shallow=False):
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        _replace(source, target)


@contextmanager
def staging_dir(root: Path = ROOT) -> Iterator[Path]:
    """A scratch folder mirroring the project; published only if the block finishes without error."""
    staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=root))
    try:
        yield staging
        _publish(staging, root)
    finally:
        shutil.rmtree(staging, ignore_errors=True)


@contextmanager
def staged_outputs(cfg: dict[str, Any], root: Path = ROOT) -> Iterator[dict[str, Any]]:
    """A copy of the config whose output paths (and README) point into the scratch folder."""
    with staging_dir(root) as staging:
        out = copy.deepcopy(cfg)
        for key in STAGED_PATHS:
            out["paths"][key] = str(staging / cfg["paths"][key])
            Path(out["paths"][key]).mkdir(parents=True, exist_ok=True)
        out["paths"]["readme"] = str(staging / "README.md")
        yield out
