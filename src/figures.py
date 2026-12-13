"""Stage 8 - six figures made with pandas plotting, saved by the pipeline."""
from __future__ import annotations

import logging
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from .common import ROOT

PALETTE = {"gold": "#e0a800", "silver": "#9aa4b2", "bronze": "#b87333",
           "primary": "#1e6f5c", "accent": "#d97706", "muted": "#94a3b8",
           "dark": "#0f172a", "light": "#e2e8f0"}


# a single medal would let a very small country top the per-capita ranking
MIN_MEDALS_PER_CAPITA_RANK = 3


def _style() -> None:
    plt.rcParams.update({
        "figure.dpi": 130,
        "savefig.dpi": 150,
        "font.size": 9,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.labelsize": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linestyle": "--",
        "legend.frameon": False,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
    })


def _save(fig: plt.Figure, cfg: dict[str, Any], name: str, logger: logging.Logger) -> str:
    path = ROOT / cfg["paths"]["figures"] / name
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    logger.info("figure saved: %s", path.name)
    return path.name


def _before_after_missing(ctx: dict[str, Any]) -> pd.DataFrame:
    """Naive exact-name join (before cleaning) vs the final integrated table."""
    raw = ctx["medals_raw"].copy()
    mapping = ctx["mapping"]
    countries = ctx["countries"]
    indicators = ctx["indicators"]
    naive = raw.merge(mapping[["team_name", "mapped_cca3", "mapped_country"]],
                      left_on="team_raw", right_on="team_name", how="left", suffixes=("", "_map"))
    naive = naive.merge(countries[["cca3", "name_common"]], left_on="mapped_cca3", right_on="cca3",
                        how="left", suffixes=("", "_country"))
    naive = naive.merge(indicators[["cca3", "year", "population", "gdp"]],
                        left_on=["mapped_cca3", "games_year"], right_on=["cca3", "year"],
                        how="left", suffixes=("", "_ind"))
    naive = naive.rename(columns={"name_common": "country_name", "population": "population_year", "gdp": "gdp_year"})
    final = ctx["medals"]
    cols = ["rank_official", "gold", "silver", "bronze", "total_reported",
            "mapped_cca3", "country_name", "population_year", "gdp_year"]
    rows = []
    for col in cols:
        before = naive[col].isna().mean() * 100 if col in naive else float("nan")
        after = final[col].isna().mean() * 100 if col in final else float("nan")
        rows.append({"column": col, "before": before, "after": after})
    return pd.DataFrame(rows).set_index("column")


def make_figures(ctx: dict[str, Any], cfg: dict[str, Any], logger: logging.Logger) -> list[dict[str, str]]:
    _style()
    figures: list[dict[str, str]] = []
    twist = cfg["project"]["twist"]
    recent = int(twist["recent_games_year"])
    case_code, case_label = twist["case_study_country"], twist["case_study_label"]
    medals = ctx["medals"]
    eff = ctx["efficiency_ranking"]
    egypt = ctx["egypt_by_games"]

    # 1. missing values per column, before and after cleaning
    miss = _before_after_missing(ctx).sort_values("after")
    ax = miss[["before", "after"]].plot.barh(figsize=(8, 4.6), color=[PALETTE["muted"], PALETTE["primary"]],
                                            width=0.72)
    ax.set_title("Missing values per column: naive join vs cleaned dataset")
    ax.set_xlabel("Missing values (% of rows)")
    ax.set_ylabel("")
    ax.legend(["Before cleaning (exact-name join)", "After cleaning"], loc="lower right")
    ax.set_xlim(0, 100)
    figures.append({"file": _save(ax.figure, cfg, "fig1_missing_before_after.png", logger),
                    "title": "Missing values per column, before and after cleaning",
                    "finding": (f"Exact-name matching left {miss.loc['mapped_cca3', 'before']:.0f}% of rows without a "
                                f"country code; after cleaning only {miss.loc['mapped_cca3', 'after']:.0f}% remain "
                                "(teams with no current country).")})

    # 2. medals against GDP, recent Games, log scale
    recent_eff = eff[(eff["games_year"] == recent) & eff["gdp_year"].notna() & (eff["total"] > 0)].copy()
    ax = recent_eff.plot.scatter(x="gdp_year", y="total", logx=True, figsize=(8, 4.8),
                                 color=PALETTE["primary"], alpha=0.65, s=36)
    ax.set_title(f"Medals vs GDP, {recent} Summer Olympics (log scale)")
    ax.set_xlabel("GDP (current US$, log scale)")
    ax.set_ylabel("Total medals")
    corr = recent_eff[["gdp_year", "total"]].rank().corr().iloc[0, 1]
    leaders = pd.concat([recent_eff.nlargest(3, "total"), recent_eff[recent_eff["cca3"] == "FRA"]])
    offsets = {"United States": (-58, -2), "China": (-30, 2), "United Kingdom": (8, -3), "France": (-38, -3)}
    for _, row in leaders.drop_duplicates("cca3").iterrows():
        ax.annotate(row["country_name"], (row["gdp_year"], row["total"]), fontsize=7,
                    xytext=offsets.get(row["country_name"], (4, 3)), textcoords="offset points")
    eg = recent_eff[recent_eff["cca3"] == case_code]
    if len(eg):
        row = eg.iloc[0]
        ax.annotate(case_label, (row["gdp_year"], row["total"]), fontsize=8, fontweight="bold",
                    color=PALETTE["accent"], xytext=(-40, 62), textcoords="offset points",
                    arrowprops={"arrowstyle": "-", "color": PALETTE["accent"]})
    figures.append({"file": _save(ax.figure, cfg, "fig2_medals_vs_gdp.png", logger),
                    "title": f"Medals against GDP, {recent} (log scale)",
                    "finding": (f"Across {len(recent_eff)} medal-winning countries in {recent}, GDP and medals have a rank "
                                f"correlation of {corr:.2f}, so richer countries tend to win more but the spread is wide. "
                                "The GDP axis is logarithmic because values span several orders of magnitude.")})

    # 3. top 15 countries by medals per million people
    recent_eff = eff[(eff["games_year"] == recent) & eff["efficiency_comparable"].astype(bool)
                     & eff["medals_per_million"].notna() & (eff["total"] >= MIN_MEDALS_PER_CAPITA_RANK)]
    top = recent_eff.nlargest(15, "medals_per_million").sort_values("medals_per_million")
    ax = top.set_index("country_name")["medals_per_million"].plot.barh(figsize=(8, 5), color=PALETTE["accent"])
    ax.set_title(f"Top 15 by medals per million people, {recent} ({MIN_MEDALS_PER_CAPITA_RANK}+ medals)")
    ax.set_xlabel("Medals per million people")
    ax.set_ylabel("")
    for i, (value, total) in enumerate(zip(top["medals_per_million"], top["total"])):
        ax.text(value, i, f" {value:.2f} ({int(total)} {'medal' if total == 1 else 'medals'})", va="center", fontsize=7)
    ax.set_xlim(0, top["medals_per_million"].max() * 1.22)
    figures.append({"file": _save(ax.figure, cfg, "fig3_top15_per_million.png", logger),
                    "title": f"Top 15 countries by medals per million people, {recent} ({MIN_MEDALS_PER_CAPITA_RANK}+ medals)",
                    "finding": (f"{top.iloc[-1]['country_name']} leads {recent} with "
                                f"{top.iloc[-1]['medals_per_million']:.2f} medals per million people, "
                                f"ahead of {top.iloc[-2]['country_name']} ({top.iloc[-2]['medals_per_million']:.2f}). "
                                f"Only countries with at least {MIN_MEDALS_PER_CAPITA_RANK} medals and a comparable "
                                "team history are ranked.")})

    # 4. Egypt's medals across all Games, with a zero bar where there was no medal
    games = sorted(int(year) for year in cfg["sources"]["wikipedia"]["pages"])
    egypt_plot = egypt.set_index("games_year")[["gold", "silver", "bronze"]].reindex(games, fill_value=0)
    ax = egypt_plot.plot.bar(stacked=True, figsize=(9, 4.6),
                            color=[PALETTE["gold"], PALETTE["silver"], PALETTE["bronze"]], width=0.7)
    ax.set_title(f"{case_label} medals at every Summer Games, {games[0]}-{games[-1]}")
    ax.set_xlabel("Games year")
    ax.set_ylabel("Medals")
    ax.legend(["Gold", "Silver", "Bronze"], loc="upper left")
    totals = egypt_plot.sum(axis=1)
    for i, value in enumerate(totals):
        ax.text(i, value + 0.08, str(int(value)), ha="center", fontsize=7,
                color=PALETTE["dark"] if value else PALETTE["muted"])
    # years in which the case-study country competed under the United Arab Republic name
    uar = medals[(medals["mapped_cca3"] == case_code) & (medals["team_name"] == "United Arab Republic")]
    for year in uar["games_year"].astype(int):
        position = games.index(year)
        ax.annotate("UAR (United\nArab Republic)", (position, totals[year] + 0.4), xytext=(position, totals[year] + 1.7),
                    ha="center", fontsize=7, arrowprops={"arrowstyle": "-", "color": PALETTE["muted"]})
    ax.set_ylim(0, totals.max() + 1.2)
    best = ", ".join(str(year) for year in totals[totals == totals.max()].index)
    note = f" The {', '.join(map(str, uar['games_year'].astype(int)))} medals were won as the United Arab Republic." \
        if len(uar) else ""
    figures.append({"file": _save(ax.figure, cfg, "fig4_egypt_medals.png", logger),
                    "title": f"{case_label} medals at every Summer Games",
                    "finding": (f"{case_label} won {int(totals.sum())} medals in {int((totals > 0).sum())} of "
                                f"{len(totals)} Games, with a best of {int(totals.max())} in {best}; zero bars are "
                                f"Games without a medal, including those not attended.{note}")})

    # 5. the main numeric column before and after cleaning
    before = ctx["medals_raw"]["total_reported"].dropna()
    after = medals["total_calc"].dropna()
    box_data = pd.DataFrame({"Before cleaning (raw totals)": before.reset_index(drop=True),
                             "After cleaning (team medals)": after.reset_index(drop=True)})
    ax = box_data.plot.box(figsize=(7, 4.4), color=PALETTE["primary"], grid=False)
    ax.set_yscale("log")
    ax.set_title("Total medals per row before and after cleaning (log scale)")
    ax.set_ylabel("Total medals (log scale)")
    ax.set_xlabel("")
    ax.grid(axis="y", alpha=0.25, linestyle="--")
    figures.append({"file": _save(ax.figure, cfg, "fig5_total_before_after.png", logger),
                    "title": "Main numeric column before and after cleaning",
                    "finding": (f"Raw rows include the tournament summary rows (maximum {before.max():,.0f} medals); after "
                                f"cleaning the median stays {after.median():.0f} but the largest real team total is "
                                f"{after.max():.0f}, so the summary row is the only extreme outlier removed.")})

    # 6. main merge: matched vs one-side-only
    stats = next(s for s in ctx["merge_stats"] if s["merge"] == "medals_to_indicators")
    indicators = ctx["indicators"]
    in_games_years = indicators["year"].isin(medals["games_year"].unique())
    right_only_rows = int(in_games_years.sum()) - stats["matched_keys"]
    merge_plot = pd.Series({"Matched medals+indicators": stats["matched_rows"],
                            "Medals only (no indicator)": stats["unmatched_left_rows"],
                            "Indicator country-years in Games\nyears, no medals": right_only_rows})
    ax = merge_plot.plot.barh(figsize=(8, 3.6), color=[PALETTE["primary"], PALETTE["accent"], PALETTE["muted"]])
    ax.set_title("Main merge (medals x population/GDP): matched vs one-sided rows")
    ax.set_xlabel("Rows")
    ax.set_xlim(0, merge_plot.max() * 1.15)
    ax.set_ylabel("")
    for i, value in enumerate(merge_plot):
        ax.text(max(value, 1), i, f" {int(value):,}", va="center", fontsize=8)
    figures.append({"file": _save(ax.figure, cfg, "fig6_main_merge.png", logger),
                    "title": "Rows matched in the main merge versus one source only",
                    "finding": (f"{stats['matched_rows']:,} medal rows matched a population/GDP row; "
                                f"{stats['unmatched_left_rows']:,} medal rows had no indicator "
                                f"(mostly pre-1960 Games). In Games years, {right_only_rows:,} indicator rows had no medal.")})

    return figures
