"""Stage 7 - validation checks with a pass/fail report."""
from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from .clean_wikipedia import count_raw_table_rows


def _check(name: str, description: str, failing: int, detail: str = "",
           rows: pd.DataFrame | None = None) -> dict[str, Any]:
    return {"rows": rows if failing else None, "check": name, "description": description, "passed": failing == 0,
            "failing_rows": int(failing), "detail": detail}


def run_validation(ctx: dict[str, Any], logger: logging.Logger) -> pd.DataFrame:
    medals = ctx["medals"]
    mapping = ctx["mapping"]
    countries = ctx["countries"]
    indicators = ctx["indicators"]
    cfg = ctx["cfg"]
    checks: list[dict[str, Any]] = []

    # 1-2 medal arithmetic
    bad_total = int((medals["total_reported"] != medals["total_calc"]).sum())
    checks.append(_check("total_equals_gold_silver_bronze",
                         "total = gold + silver + bronze for every medal row", bad_total,
                         f"max |difference| = {int((medals['total_reported'] - medals['total_calc']).abs().max())}",
                         medals.loc[medals["total_reported"] != medals["total_calc"],
                                    ["games_year", "team_name", "gold", "silver", "bronze", "total_reported"]]))
    negative = (medals[["gold", "silver", "bronze", "total_reported"]] < 0).any(axis=1)
    checks.append(_check("no_negative_medal_counts", "no medal count is negative", int(negative.sum()),
                         rows=medals.loc[negative, ["games_year", "team_name", "gold", "silver", "bronze"]]))

    # 3 one row per Games and team
    dup = medals.duplicated(subset=["games_year", "team_name"])
    checks.append(_check("unique_games_team", "each Games appears once per team", int(dup.sum()),
                         rows=medals.loc[dup, ["games_year", "team_name"]]))

    # 4-5 Games coverage and window
    n_games = medals["games_year"].nunique()
    expected = cfg["validation"]["expected_min_games"]
    checks.append(_check("all_summer_games_present", f"at least {expected} Summer Games present",
                         max(0, expected - n_games), f"{n_games} Games: {medals['games_year'].min()}-{medals['games_year'].max()}"))
    lo, hi = cfg["project"]["twist"]["games_window"]
    outside = ~medals["games_year"].between(lo, hi)
    checks.append(_check("games_years_in_window", f"Games years within {lo}-{hi}", int(outside.sum()),
                         rows=medals.loc[outside, ["games_year", "team_name"]]))

    # 6 UTC dates parse
    parsed = pd.to_datetime(medals["games_date_utc"], format="%Y-%m-%dT%H:%M:%SZ", utc=True, errors="coerce")
    checks.append(_check("games_dates_valid_utc", "every Games date parses as UTC", int(parsed.isna().sum()),
                         "explicit format %Y-%m-%dT%H:%M:%SZ"))

    # 7-9 mapping
    map_dup = int(mapping.duplicated(subset=["team_name"]).sum())
    checks.append(_check("mapping_unique_per_team", "one mapping row per historical team name", map_dup))
    unreviewed = ~mapping["reviewed"].astype(bool)
    columns = [c for c in ("team_name", "fuzzy_candidate", "fuzzy_score", "note") if c in mapping]
    checks.append(_check("mapping_reviewed", "every mapping decision is reviewed", int(unreviewed.sum()),
                         rows=mapping.loc[unreviewed, columns]))
    mapped = mapping[mapping["mapped_cca3"].notna()]
    missing_codes = int((~mapped["mapped_cca3"].isin(set(countries["cca3"]))).sum())
    checks.append(_check("mapped_codes_exist", "every mapped country code exists in the country dimension",
                         missing_codes, f"{len(mapped)} mapped teams, {mapping['mapped_cca3'].isna().sum()} unmapped"))

    # 10-11 country and indicator dimensions
    checks.append(_check("country_codes_unique", "ISO3 code is unique in the country dimension",
                         int(countries["cca3"].duplicated().sum())))
    ind_dup = int(indicators.duplicated(subset=["cca3", "year"]).sum())
    checks.append(_check("indicators_unique_country_year", "one indicator row per country-year", ind_dup))
    bad_values = int(((indicators[["population", "gdp"]] <= 0) & indicators[["population", "gdp"]].notna()).any(axis=1).sum())
    checks.append(_check("indicators_positive", "population and GDP are positive when present", bad_values))

    # 12 raw provenance
    manifest = ctx.get("manifest_check")
    if manifest is None:
        checks.append(_check("manifest_hashes_match", "raw files match MANIFEST.csv hashes", 1, "manifest not available"))
    else:
        bad_hash = int((~manifest["hash_ok"] | ~manifest["exists"]).sum())
        checks.append(_check("manifest_hashes_match", "raw files match MANIFEST.csv hashes", bad_hash,
                             f"{len(manifest)} raw files re-hashed",
                             manifest.loc[~manifest["hash_ok"] | ~manifest["exists"], ["file", "exists", "hash_ok"]]))

    # 13-15 row reconciliation (raw data rows = final + rejected)
    if manifest is not None:
        wb_mask = manifest["source"].eq("worldbank") & manifest["file"].astype(str).str.endswith(".zip")
        wb_raw = int(manifest[wb_mask]["rows"].dropna().sum())
    else:
        wb_raw = -1
    wiki_raw, pages_without_table = count_raw_table_rows(cfg)
    wiki_rows = len(ctx["medals_kept"]) + len(ctx["medals_rejected"])
    checks.append(_check("medal_rows_reconcile", "Wikipedia raw rows = kept + rejected",
                         abs(wiki_raw - wiki_rows) + pages_without_table,
                         f"raw <tr> rows={wiki_raw}, pages without table={pages_without_table}, kept={len(ctx['medals_kept'])}, rejected={len(ctx['medals_rejected'])}"))
    wb_rows = len(ctx["wb_kept"]) + len(ctx["wb_rejected"])
    checks.append(_check("indicator_rows_reconcile", "World Bank raw rows = kept + rejected", abs(wb_raw - wb_rows),
                         f"raw={wb_raw}, kept={len(ctx['wb_kept'])}, rejected={len(ctx['wb_rejected'])}"))
    country_raw = int(manifest[manifest["source"] == "countries"]["rows"].dropna().sum()) if manifest is not None else -1
    country_rows = len(countries) + len(ctx["countries_rejected"])
    checks.append(_check("country_rows_reconcile", "country raw rows = kept + rejected", abs(country_raw - country_rows),
                         f"raw={country_raw}, kept={len(countries)}, rejected={len(ctx['countries_rejected'])}"))

    # 16 host markers removed from names
    marked = int(medals["team_name"].str.contains(r"[*‡†]", regex=True, na=False).sum())
    checks.append(_check("host_markers_removed", "no host/footnote markers left in team names", marked,
                         f"{int(medals['host_marker'].sum())} host rows flagged"))

    # 17 required fields
    required = ["games_year", "team_name", "gold", "silver", "bronze", "total_calc"]
    missing = int(medals[required].isna().any(axis=1).sum())
    checks.append(_check("required_fields_present", "required medal fields are never null", missing))

    # 18 merge cardinality recorded
    bad_merge = int(sum(1 for s in ctx["merge_stats"] if not s["right_key_unique"]))
    checks.append(_check("merge_right_keys_unique", "every merge's right key is unique (cardinality checked)",
                         bad_merge, f"{len(ctx['merge_stats'])} merges checked"))

    failing_rows = {c["check"]: c["rows"] for c in checks if c["rows"] is not None}
    report = pd.DataFrame([{k: v for k, v in c.items() if k != "rows"} for c in checks])
    report.attrs["failing_rows"] = failing_rows
    logger.info("validation: %s/%s checks passed", int(report['passed'].sum()), len(report))
    for _, row in report[~report["passed"]].iterrows():
        logger.warning("validation FAILED: %s (%s rows) %s", row["check"], row["failing_rows"], row["detail"])
    return report
