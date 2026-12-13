"""Stage 2b - country dimension from the REST Countries-equivalent metadata."""
from __future__ import annotations

import json
import logging
from typing import Any

import pandas as pd

from .provenance import raw_latest, set_raw_rows
from .text_features import normalize_arabic

SOURCE = "countries"


def _arabic_name(record: dict[str, Any]) -> str:
    translations = record.get("name", {}).get("native", {}) or {}
    if "ara" in translations:
        return translations["ara"].get("common", "")
    # mledoze keeps Arabic only in translations for some records
    trans = record.get("translations", {}) or {}
    if "ara" in trans:
        return trans["ara"].get("common", "")
    return ""


def clean_countries(cfg: dict[str, Any], logger: logging.Logger) -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = raw_latest(cfg, SOURCE, "countries", "json")
    if raw is None:
        raise FileNotFoundError("country metadata snapshot missing - run the fetch stage first")
    with open(raw, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    # keep only the fields listed in config.yaml (sources.countries.fields)
    fields = [f.strip() for f in cfg["sources"]["countries"]["fields"].split(",")]
    projected = [{key: record[key] for key in fields if key in record} for record in payload]
    before, after = (len(json.dumps(data, ensure_ascii=False).encode()) for data in (payload, projected))
    logger.info("countries field projection: %s fields, %s -> %s bytes", len(fields), f"{before:,}", f"{after:,}")

    rows = []
    for record in projected:
        name = record.get("name") or {}
        currencies = record.get("currencies") or {}
        cur_code = next(iter(currencies), "")
        cur = currencies.get(cur_code, {}) if cur_code else {}
        rows.append({
            "cca2": record.get("cca2"),
            "cca3": record.get("cca3"),
            "ccn3": record.get("ccn3"),
            "cioc": record.get("cioc"),
            "name_common": name.get("common"),
            "name_official": name.get("official"),
            "name_ar": _arabic_name(record),
            "region": record.get("region"),
            "subregion": record.get("subregion"),
            "capital": "; ".join(record.get("capital") or []),
            "currency_code": cur_code,
            "currency_name": cur.get("name", ""),
            "currency_symbol": cur.get("symbol", ""),
            "flag_emoji": record.get("flag", ""),
            "area_km2": record.get("area"),
            "independent": record.get("independent"),
            "un_member": record.get("unMember"),
            "_raw_present": record.get("cca3") is not None,
        })

    df = pd.DataFrame(rows)
    missing_key = df["cca3"].isna() | df["name_common"].isna()
    dup = df.duplicated(subset=["cca3"], keep="first")
    mask = missing_key | dup
    rejected = df[mask].copy()
    rejected["reject_reason"] = ["missing_country_key" if m else "duplicate_cca3"
                                 for m in missing_key[mask]]
    countries = df[~mask].copy().drop(columns=["_raw_present"])
    countries["cca3"] = countries["cca3"].str.upper().str.strip()
    # The metadata file uses UNK for Kosovo; REST Countries (and our app) uses XKX.
    countries["cca3"] = countries["cca3"].replace({"UNK": "XKX"})
    countries["name_ar_normalized"] = countries["name_ar"].map(normalize_arabic)
    countries = countries.sort_values("cca3").reset_index(drop=True)
    logger.info("countries rows: raw=%s kept=%s rejected=%s", len(df), len(countries), len(rejected))
    set_raw_rows(cfg, raw, len(payload), notes="country metadata records")
    return countries, rejected
