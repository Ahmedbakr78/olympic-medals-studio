"""Stage 1c - World Bank bulk CSV downloads and paginated country API."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from .common import ROOT, PoliteClient, write_json
from .provenance import raw_latest, save_raw, set_raw_rows

SOURCE = "worldbank"


def fetch_worldbank(cfg: dict[str, Any], client: PoliteClient, logger: logging.Logger) -> dict[str, Path]:
    wb = cfg["sources"]["worldbank"]
    out: dict[str, Path] = {}

    # 1) Bulk CSV downloads (zip): metadata lines, one column per year, aggregates.
    for key, indicator in wb["indicators"].items():
        path = raw_latest(cfg, SOURCE, key, "zip")
        if path is None:
            url = f"{wb['base_indicator_url']}/{indicator}?downloadformat={wb['download_format']}"
            resp = client.get(url, cache_name=f"worldbank_{key}.zip", timeout=90)
            path = save_raw(cfg, SOURCE, key, resp.content, "zip", url,
                            notes=f"World Bank bulk CSV {indicator}")
        out[key] = path
        logger.info("worldbank %s -> %s", key, path.name)

    # 2) Country metadata from the API, paginated: proves pagination, retries, timeouts.
    meta_path = raw_latest(cfg, SOURCE, "country_metadata", "json")
    if meta_path is None:
        per_page = wb["country_api_per_page"]
        page, pages, records = 1, 1, []
        while page <= pages:
            url = f"{wb['country_api_url']}?format=json&per_page={per_page}&page={page}"
            resp = client.get(url, cache_name=f"worldbank_country_metadata_p{page}.json")
            payload = resp.json()
            pages = int(payload[0]["pages"])
            records.extend(payload[1])
            logger.info("worldbank country API page %s/%s", page, pages)
            page += 1
        # merged pages, written under data/raw/worldbank as a single JSON snapshot
        meta_path = save_raw(cfg, SOURCE, "country_metadata",
                             json.dumps(records, ensure_ascii=False, indent=2).encode(),
                             "json", f"{wb['country_api_url']}?format=json",
                             notes=f"country metadata API, {len(records)} records, {pages} pages")
        write_json(ROOT / cfg["paths"]["interim"] / "worldbank_country_metadata_pages.json",
                   {"pages": pages, "per_page": per_page, "records": len(records)})
    records = json.loads(meta_path.read_text(encoding="utf-8"))
    set_raw_rows(cfg, meta_path, len(records),
                 notes="country metadata API, paginated")
    out["country_metadata"] = meta_path
    return out
