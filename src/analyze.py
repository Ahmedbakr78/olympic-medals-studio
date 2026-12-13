"""Stage 6 - analysis: country-year medals, efficiency ranking and the Egypt case study."""
from __future__ import annotations

import logging
from typing import Any

import pandas as pd


def _safe_div(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    denominator = denominator.where(denominator > 0)
    return numerator / denominator


# A team mapped to a successor state (East Germany, Soviet Union, United Arab Republic, ...) represented a
# different population and economy from today's country, so its medals must not be divided by them.
NOT_COMPARABLE_TYPES = ("successor", "defunct")


def analyze(medals: pd.DataFrame, cfg: dict[str, Any], logger: logging.Logger) -> dict[str, pd.DataFrame]:
    twist = cfg["project"]["twist"]
    case_code = twist["case_study_country"]

    # country x Games medals (mapped teams only; original team rows stay in the medal table)
    mapped = medals[medals["mapped_cca3"].notna()].copy()
    by_country = (mapped.groupby(["games_year", "mapped_cca3", "country_name", "region", "subregion", "flag_emoji"], dropna=False)
                  .agg(gold=("gold", "sum"), silver=("silver", "sum"), bronze=("bronze", "sum"),
                       total=("total_calc", "sum"), team_rows=("team_name", "nunique"),
                       historical_team_rows=("mapping_type", lambda s: int((s == "successor").sum())),
                       efficiency_comparable=("mapping_type", lambda s: not s.isin(NOT_COMPARABLE_TYPES).any()))
                  .reset_index()
                  .rename(columns={"mapped_cca3": "cca3"}))
    by_country["total_reported_sum"] = by_country["gold"] + by_country["silver"] + by_country["bronze"]

    indicators = medals[["mapped_cca3", "games_year", "population_year", "gdp_year"]].dropna(
        subset=["mapped_cca3"]).drop_duplicates(subset=["mapped_cca3", "games_year"])
    indicators = indicators.rename(columns={"mapped_cca3": "cca3", "games_year": "games_year"})
    eff = by_country.merge(indicators, on=["cca3", "games_year"], how="left")
    eff["medals_per_million"] = _safe_div(eff["total"], eff["population_year"] / 1e6)
    eff["medals_per_billion_gdp"] = _safe_div(eff["total"], eff["gdp_year"] / 1e9)
    eff.loc[~eff["efficiency_comparable"], ["medals_per_million", "medals_per_billion_gdp"]] = float("nan")
    eff["rank_per_million"] = (eff.groupby("games_year")["medals_per_million"]
                               .rank(method="min", ascending=False))
    eff["rank_per_billion_gdp"] = (eff.groupby("games_year")["medals_per_billion_gdp"]
                                   .rank(method="min", ascending=False))
    eff = eff.sort_values(["games_year", "rank_per_million"], na_position="last").reset_index(drop=True)

    # Egypt case study across all Games
    egypt = medals[medals["mapped_cca3"] == case_code].copy()
    egypt_by_games = (egypt.groupby("games_year")
                      .agg(gold=("gold", "sum"), silver=("silver", "sum"), bronze=("bronze", "sum"),
                           total=("total_calc", "sum"),
                           efficiency_comparable=("mapping_type", lambda s: not s.isin(NOT_COMPARABLE_TYPES).any()))
                      .reset_index().sort_values("games_year"))
    egypt_indicators = indicators[indicators["cca3"] == case_code][["games_year", "population_year", "gdp_year"]]
    egypt_by_games = egypt_by_games.merge(egypt_indicators, on="games_year", how="left")
    egypt_by_games["medals_per_million"] = _safe_div(egypt_by_games["total"], egypt_by_games["population_year"] / 1e6)

    egypt_by_games.loc[~egypt_by_games["efficiency_comparable"].astype(bool), "medals_per_million"] = float("nan")

    logger.info("analysis: %s country-Games medal rows, %s Games with efficiency, Egypt medals=%s",
                len(by_country), eff["games_year"].nunique(), int(egypt["total_calc"].sum()))
    return {"medals_by_country_games": by_country, "efficiency_ranking": eff,
            "egypt_by_games": egypt_by_games, "egypt_rows": egypt}
