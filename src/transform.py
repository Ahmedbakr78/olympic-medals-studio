"""Stage 3 - tidy reshaping and derived columns."""
from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from .dates import games_date_utc, indicator_date_utc


def transform_medals(medals: pd.DataFrame, logger: logging.Logger) -> pd.DataFrame:
    df = medals.copy()
    df["games_label"] = df["games_year"].astype(int).astype(str) + " Summer Olympics"
    df["games_date_utc"] = [games_date_utc(y, logger) for y in df["games_year"]]
    df["total_calc"] = df[["gold", "silver", "bronze"]].sum(axis=1)
    df["total_discrepancy"] = df["total_reported"] - df["total_calc"]
    # stacking all Games: one row per Games and original team
    df = df.sort_values(["games_year", "rank_official", "team_name"], na_position="last").reset_index(drop=True)
    logger.info("medals stacked: %s rows across %s Games", len(df), df["games_year"].nunique())
    return df


def transform_indicators(wb_long: pd.DataFrame, logger: logging.Logger) -> pd.DataFrame:
    """Reshape the World Bank long table into one row per country-year."""
    wide = (wb_long.pivot_table(index=["country_code", "country_name", "year"],
                                columns="indicator_key", values="value", aggfunc="first")
            .reset_index())
    wide.columns.name = None
    for col in ("population", "gdp"):
        if col not in wide.columns:
            wide[col] = pd.NA
    wide = wide.rename(columns={"country_code": "cca3", "country_name": "wb_country_name"})
    wide["year"] = wide["year"].astype(int)
    wide["indicator_date_utc"] = [indicator_date_utc(y, logger) for y in wide["year"]]
    before = len(wide)
    wide = wide[wide["population"].notna() | wide["gdp"].notna()].reset_index(drop=True)
    logger.info("indicators reshaped: %s country-year rows (%s all-missing rows dropped)", len(wide), before - len(wide))
    return wide
