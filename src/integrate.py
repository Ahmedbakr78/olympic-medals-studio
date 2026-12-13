"""Stage 5 - integration with cardinality and match-count checks for every merge."""
from __future__ import annotations

import logging
from typing import Any

import pandas as pd


def _merge(left: pd.DataFrame, right: pd.DataFrame, on: list[str], how: str, name: str,
           logger: logging.Logger, validate: str | None = None) -> tuple[pd.DataFrame, dict[str, Any]]:
    left_keys = left[on].drop_duplicates().dropna()
    right_keys = right[on].drop_duplicates().dropna()
    left_unique = not left.duplicated(subset=on).any()
    right_unique = not right.duplicated(subset=on).any()
    merged = pd.merge(left, right, on=on, how=how, validate=validate,
                      suffixes=("", f"_{name}_y"), indicator="_merge_status")
    matched_rows = int((merged["_merge_status"] == "both").sum())
    merged = merged.drop(columns=["_merge_status"])
    both_keys = left_keys.merge(right_keys, on=on, how="inner")
    stats = {
        "merge": name,
        "keys": " + ".join(on),
        "left_rows": len(left),
        "right_rows": len(right),
        "rows_before": len(left),
        "rows_after": len(merged),
        "left_key_unique": left_unique,
        "right_key_unique": right_unique,
        "matched_keys": len(both_keys),
        "left_only_keys": len(left_keys) - len(both_keys),
        "right_only_keys": len(right_keys) - len(both_keys),
        "matched_rows": matched_rows,
        "unmatched_left_rows": len(left) - matched_rows,
    }
    logger.info("merge %-24s keys=%s rows %s->%s matched_rows=%s left_only_keys=%s right_only_keys=%s",
                name, stats["keys"], len(left), len(merged), matched_rows,
                stats["left_only_keys"], stats["right_only_keys"])
    return merged, stats


def integrate(medals: pd.DataFrame, mapping: pd.DataFrame, countries: pd.DataFrame,
              indicators: pd.DataFrame, wb_metadata: pd.DataFrame,
              logger: logging.Logger) -> tuple[dict[str, pd.DataFrame], list[dict[str, Any]]]:
    stats: list[dict[str, Any]] = []

    # 1) medals -> reviewed team mapping (many-to-one: exactly one mapping per team name)
    map_cols = ["team_name", "mapped_cca3", "mapped_country", "mapping_type", "mapping_method",
                "confidence", "reviewed", "note"]
    medals_map, s = _merge(medals, mapping[map_cols], ["team_name"], "left", "medals_to_mapping",
                           logger, validate="many_to_one")
    stats.append(s)

    # 2) medals -> country details by ISO3 (many-to-one; unmapped teams stay, flagged)
    country_cols = ["cca3", "cca2", "name_common", "name_ar", "region", "subregion", "capital",
                    "flag_emoji", "currency_code", "currency_name", "currency_symbol", "area_km2"]
    right = countries[country_cols].rename(columns={"cca3": "mapped_cca3", "name_common": "country_name"})
    medals_country, s = _merge(medals_map, right, ["mapped_cca3"], "left", "medals_to_countries",
                               logger, validate="many_to_one")
    medals_country["has_current_country"] = medals_country["country_name"].notna()
    stats.append(s)

    # 3) medals -> population/GDP by country and Games year (many-to-one)
    ind_cols = ["cca3", "year", "population", "gdp", "indicator_date_utc"]
    right = indicators[ind_cols].rename(columns={"cca3": "mapped_cca3", "year": "games_year",
                                                "population": "population_year", "gdp": "gdp_year"})
    medals_ind, s = _merge(medals_country, right, ["mapped_cca3", "games_year"], "left",
                           "medals_to_indicators", logger, validate="many_to_one")
    stats.append(s)

    # 4) country dimension -> World Bank country metadata (income level, WB region)
    wb_cols = ["cca3", "region_name", "income_level", "capital_city"]
    countries_enriched, s = _merge(countries, wb_metadata[wb_cols], ["cca3"], "left",
                                   "countries_to_wb_metadata", logger, validate="one_to_one")
    stats.append(s)

    return {"medals": medals_ind, "countries": countries_enriched}, stats
