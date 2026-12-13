"""Stage 2c - World Bank bulk CSV cleaning (metadata lines, wide years, aggregates)."""
from __future__ import annotations

import csv
import json
import logging
import re
import zipfile
from datetime import datetime, timezone
from typing import Any

import pandas as pd

from .common import ROOT
from .provenance import raw_latest, set_raw_rows

SOURCE = "worldbank"


def _read_bulk_csv(path) -> tuple[pd.DataFrame, dict[str, Any]]:
    with zipfile.ZipFile(path) as zf:
        data_name = sorted(n for n in zf.namelist() if n.startswith("API_") and n.endswith(".csv"))[0]
        with zf.open(data_name) as fh:
            lines = [fh.readline().decode("utf-8-sig") for _ in range(6)]
            fh.seek(0)
            df = pd.read_csv(fh, skiprows=4, dtype={"Country Code": str}, encoding="utf-8-sig")
    meta: dict[str, Any] = {"zip_member": data_name, "metadata_lines": [ln.strip() for ln in lines if ln.strip()]}
    last_updated_raw = ""
    for line in lines:
        if "Last Updated Date" in line:
            parts = next(csv.reader([line]))
            last_updated_raw = parts[1] if len(parts) > 1 else ""
    meta["last_updated_raw"] = last_updated_raw
    try:
        meta["last_updated_utc"] = datetime.strptime(last_updated_raw, "%Y-%m-%d").replace(
            tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        meta["last_updated_utc"] = None
        meta["date_error"] = f"invalid World Bank date: {last_updated_raw!r}"
    return df, meta


def _wb_economies(cfg: dict[str, Any]) -> tuple[set[str], set[str]]:
    path = raw_latest(cfg, SOURCE, "country_metadata", "json")
    if path is None:
        return set(), set()
    with open(path, "r", encoding="utf-8") as fh:
        records = json.load(fh)
    economies = {r["id"] for r in records if (r.get("region") or {}).get("value", "").strip() != "Aggregates"}
    aggregates = {r["id"] for r in records if (r.get("region") or {}).get("value", "").strip() == "Aggregates"}
    return economies, aggregates


def clean_wb_country_metadata(cfg: dict[str, Any], logger: logging.Logger) -> pd.DataFrame:
    """World Bank country metadata API -> income level / region dimension."""
    path = raw_latest(cfg, SOURCE, "country_metadata", "json")
    if path is None:
        raise FileNotFoundError("World Bank country metadata snapshot missing")
    with open(path, "r", encoding="utf-8") as fh:
        records = json.load(fh)
    rows = []
    for r in records:
        region = (r.get("region") or {}).get("value", "").strip()
        if region == "Aggregates":
            continue
        rows.append({
            "cca3": r.get("id"),
            "iso2": r.get("iso2Code"),
            "wb_name": r.get("name"),
            "region_name": region,
            "income_level": (r.get("incomeLevel") or {}).get("value", "").strip(),
            "capital_city": r.get("capitalCity") or "",
        })
    df = pd.DataFrame(rows).dropna(subset=["cca3"]).drop_duplicates(subset=["cca3"], keep="first")
    logger.info("World Bank country metadata: %s economies", len(df))
    return df.reset_index(drop=True)


def clean_worldbank(cfg: dict[str, Any], logger: logging.Logger) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    _, aggregates = _wb_economies(cfg)
    all_kept: list[pd.DataFrame] = []
    all_rejected: list[pd.DataFrame] = []
    meta_out: dict[str, Any] = {}

    for key, indicator in cfg["sources"]["worldbank"]["indicators"].items():
        path = raw_latest(cfg, SOURCE, key, "zip")
        if path is None:
            raise FileNotFoundError(f"World Bank snapshot missing for {key}")
        df, meta = _read_bulk_csv(path)
        meta.update({"indicator": indicator, "aggregate_codes_in_metadata": len(aggregates)})
        meta_out[key] = meta

        year_cols = [c for c in df.columns if re.fullmatch(r"\d{4}", str(c))]
        id_cols = ["Country Name", "Country Code", "Indicator Name", "Indicator Code"]
        long = df.melt(id_vars=id_cols, value_vars=year_cols, var_name="year", value_name="value")
        long["year"] = long["year"].astype(int)
        long["value"] = pd.to_numeric(long["value"], errors="coerce")
        long = long.rename(columns={"Country Name": "country_name", "Country Code": "country_code",
                                    "Indicator Name": "indicator_name", "Indicator Code": "indicator_code"})
        long["indicator_key"] = key

        is_aggregate = long["country_code"].isin(aggregates)
        invalid = (~is_aggregate) & long["value"].notna() & (long["value"] <= 0)
        mask = is_aggregate | invalid
        rejected = long[mask].copy()
        rejected["reject_reason"] = ["regional_aggregate" if a else "non_positive_value"
                                    for a in is_aggregate[mask]]
        kept = long[~mask].copy()

        assert len(kept) + len(rejected) == len(long)
        logger.info("worldbank %s rows: raw=%s kept=%s rejected=%s (aggregates=%s, invalid=%s)",
                    key, len(long), len(kept), len(rejected), int(is_aggregate.sum()), int(invalid.sum()))
        set_raw_rows(cfg, path, len(long), notes=f"bulk CSV rows melted to country-year ({indicator})")
        all_kept.append(kept)
        all_rejected.append(rejected)

    kept_df = pd.concat(all_kept, ignore_index=True)
    rej_df = pd.concat(all_rejected, ignore_index=True)
    ROOT.joinpath(cfg["paths"]["interim"]).mkdir(parents=True, exist_ok=True)
    with open(ROOT / cfg["paths"]["interim"] / "worldbank_metadata.json", "w", encoding="utf-8", newline="\n") as fh:
        json.dump(meta_out, fh, indent=2)
    return kept_df, rej_df, meta_out
