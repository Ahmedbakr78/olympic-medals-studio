"""Stage 1b - country metadata API/file (REST Countries equivalent)."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from .common import PoliteClient
from .provenance import raw_latest, save_raw

SOURCE = "countries"


def fetch_countries(cfg: dict[str, Any], client: PoliteClient, logger: logging.Logger) -> Path:
    """Download the country metadata JSON once and keep it as a raw snapshot.

    The course link was restcountries.com/v3.1; that API was retired mid-project
    and now demands a key. We use the equivalent upstream open dataset instead
    (see reports/source_evaluation.md). The fields listed in config.yaml are
    projected later, in clean_countries.py.
    """
    path = raw_latest(cfg, SOURCE, "countries", "json")
    if path is None:
        url = cfg["sources"]["countries"]["url"]
        resp = client.get(url, cache_name="countries.json")
        path = save_raw(cfg, SOURCE, "countries", resp.content, "json", url,
                        notes="REST Countries equivalent metadata (mledoze/countries)")
    logger.info("countries -> %s", path.name)
    return path
