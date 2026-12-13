"""Stage 9 - publishing: final datasets, data dictionary, reports, README and app data."""
from __future__ import annotations

import json
import logging
import math
from pathlib import Path
from typing import Any

import pandas as pd

from .common import ROOT

REPORT_TITLES = {
    "source_evaluation.md": "Source evaluation",
    "data_quality_report.md": "Data quality report",
    "integration_report.md": "Integration report",
    "validation_report.md": "Validation report",
    "visualization_notes.md": "Visualization notes",
}


def md_table(df: pd.DataFrame, max_rows: int = 40) -> str:
    """Small markdown table writer (no tabulate dependency)."""
    if df is None or len(df) == 0:
        return "_(none)_"
    view = df.head(max_rows).copy()
    cols = [str(c) for c in view.columns]
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for _, row in view.iterrows():
        cells = []
        for value in row:
            if isinstance(value, float):
                text = f"{value:,.3f}".rstrip("0").rstrip(".") if pd.notna(value) else ""
            else:
                text = "" if pd.isna(value) else str(value)
            cells.append(text.replace("|", "\\|").replace("\n", " "))
        lines.append("| " + " | ".join(cells) + " |")
    if len(df) > max_rows:
        lines.append(f"\n_({len(df) - max_rows} more rows in the CSV version)_")
    return "\n".join(lines)


def _write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8")


def _snapshot_stamp(cfg: dict[str, Any]) -> str:
    """Time of the newest raw snapshot. Used instead of the clock so re-runs give identical files."""
    manifest = pd.read_csv(ROOT / cfg["paths"]["raw"] / "MANIFEST.csv")
    return str(manifest["retrieved_at_utc"].max())


def _json_safe(value: Any) -> Any:
    """Replace NaN/Infinity (invalid JSON) with null, recursively."""
    if isinstance(value, float):
        return None if math.isnan(value) or math.isinf(value) else value
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    return value


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(_json_safe(payload), fh, ensure_ascii=False, indent=1, allow_nan=False, default=str)


# --------------------------------------------------------------------------------------
# final datasets and app data
# --------------------------------------------------------------------------------------
FINAL_MEDAL_COLUMNS = [
    "games_year", "games_label", "games_date_utc", "team_raw", "team_name", "host_marker",
    "rank_official", "gold", "silver", "bronze", "total_calc", "total_reported",
    "total_discrepancy", "mapped_cca3", "mapped_country", "mapping_type", "country_name",
    "region", "subregion", "flag_emoji", "population_year", "gdp_year", "has_current_country",
    "layout", "source_file",
]


# Data dictionary: descriptions shared by several datasets, then per-dataset entries (these win).
SHARED_COLUMNS = {
    'games_year': ('Nominal year of the Summer Games (Tokyo 2020 keeps 2020); key for the World Bank merge', 'Raw: page list in config.yaml'),
    'gold': ('Gold medals', 'Raw: Wikipedia medal table column Gold'),
    'silver': ('Silver medals', 'Raw: Wikipedia medal table column Silver'),
    'bronze': ('Bronze medals', 'Raw: Wikipedia medal table column Bronze'),
    'team_name': ('Team name after removing host/medal-change markers and footnotes', 'Derived: cleaned from team_raw'),
    'mapped_cca3': ('ISO3 code of the current country the team is mapped to; blank when unmapped', 'Derived: team mapping (src/team_mapping.py)'),
    'mapped_country': ('Country name of the mapped code', 'Derived: team mapping (src/team_mapping.py)'),
    'mapping_type': ('current / renamed / successor / multinational / defunct / unmapped', 'Derived: team mapping (src/team_mapping.py)'),
    'country_name': ('Common name of the mapped country', 'Raw: countries metadata (mledoze) name.common'),
    'region': ('World region', 'Raw: countries metadata (mledoze) region'),
    'subregion': ('World subregion', 'Raw: countries metadata (mledoze) subregion'),
    'flag_emoji': ('Flag emoji', 'Raw: countries metadata (mledoze) flag'),
    'cca3': ('ISO 3166-1 alpha-3 country code (Kosovo is XKX)', 'Raw: countries metadata (mledoze) cca3'),
    'population_year': ('Population of the mapped country in the Games year', 'Raw: World Bank SP.POP.TOTL'),
    'gdp_year': ('GDP of the mapped country in the Games year, current US$', 'Raw: World Bank NY.GDP.MKTP.CD'),
}
DATASET_COLUMNS = {
    'olympic_medals.csv': {
        'games_label': ('Games name, e.g. 2024 Summer Olympics', 'Derived from games_year'),
        'games_date_utc': ('Opening date of the Games, 00:00 UTC (Tokyo 2020 opened 2021-07-23)', 'Derived: fixed date table in src/dates.py'),
        'team_raw': ('Team name exactly as scraped, including markers and footnotes', 'Raw: Wikipedia medal table team cell'),
        'host_marker': ('True when the row carried the host-nation marker (*)', 'Derived from the marker in team_raw'),
        'rank_official': ('Official rank shown in the table (ties share a rank)', 'Raw: Wikipedia medal table column Rank'),
        'total_medals': ('Gold + silver + bronze, computed', 'Derived'),
        'total_reported': ('Total as printed in the table', 'Raw: Wikipedia medal table column Total'),
        'total_discrepancy': ('total_reported minus total_medals', 'Derived'),
        'has_current_country': ('False for teams with no current country (multinational, defunct, unmapped)', 'Derived from the country merge'),
        'layout': ('Table layout parser used (rank_nation / rank_noc)', 'Derived: scraper'),
        'source_file': ('Cached raw page this row came from', 'Derived: provenance'),
    },
    'countries.csv': {
        'cca2': ('ISO 3166-1 alpha-2 code', 'Raw: countries metadata (mledoze) cca2'),
        'ccn3': ('ISO 3166-1 numeric code, kept as text with leading zeros', 'Raw: countries metadata (mledoze) ccn3'),
        'cioc': ('IOC code of the country', 'Raw: countries metadata (mledoze) cioc'),
        'name_common': ('Common English name', 'Raw: countries metadata (mledoze) name.common'),
        'name_official': ('Official English name', 'Raw: countries metadata (mledoze) name.official'),
        'name_ar': ('Arabic common name', 'Raw: countries metadata (mledoze) name.native.ara or translations.ara'),
        'capital': ('Capital city or cities, separated by ;', 'Raw: countries metadata (mledoze) capital'),
        'currency_code': ('First listed currency code', 'Raw: countries metadata (mledoze) currencies'),
        'currency_name': ('Name of that currency', 'Raw: countries metadata (mledoze) currencies.name'),
        'currency_symbol': ('Symbol of that currency', 'Raw: countries metadata (mledoze) currencies.symbol'),
        'area_km2': ('Area in square kilometres', 'Raw: countries metadata (mledoze) area'),
        'independent': ('Independent state flag', 'Raw: countries metadata (mledoze) independent'),
        'un_member': ('United Nations member flag', 'Raw: countries metadata (mledoze) unMember'),
        'name_ar_normalized': ('Arabic name with letter variants and diacritics normalised, for search', 'Derived from name_ar'),
        'region_name': ('World Bank region', 'Raw: World Bank country API region.value'),
        'income_level': ('World Bank income level', 'Raw: World Bank country API incomeLevel.value'),
        'capital_city': ('Capital city as listed by the World Bank', 'Raw: World Bank country API capitalCity'),
    },
    'indicators_country_year.csv': {
        'cca3': ('ISO3 country code', 'Raw: World Bank bulk CSV column Country Code'),
        'wb_country_name': ('Country name used by the World Bank', 'Raw: World Bank bulk CSV column Country Name'),
        'year': ('Indicator year', 'Derived: year columns reshaped to rows'),
        'population': ('Total population', 'Raw: World Bank SP.POP.TOTL'),
        'gdp': ('GDP, current US$', 'Raw: World Bank NY.GDP.MKTP.CD'),
        'indicator_date_utc': ('31 December of the indicator year, UTC', 'Derived from year'),
    },
    'efficiency_ranking.csv': {
        'cca3': ('ISO3 code of the country the team rows were aggregated into', 'Derived: team mapping (src/team_mapping.py)'),
        'gold': ("Gold medals summed over the country's teams in the Games", 'Derived: sum of gold'),
        'silver': ("Silver medals summed over the country's teams in the Games", 'Derived: sum of silver'),
        'bronze': ("Bronze medals summed over the country's teams in the Games", 'Derived: sum of bronze'),
        'total': ('Total medals of the country in the Games', 'Derived: sum of total_medals'),
        'total_reported_sum': ('Gold + silver + bronze of this aggregated row (same value as total)', 'Derived'),
        'team_rows': ('Distinct team names aggregated into this country-Games row', 'Derived'),
        'historical_team_rows': ('Aggregated rows that came from a successor-type team', 'Derived'),
        'efficiency_comparable': ('False when the row includes a successor or defunct team; then no efficiency metric', 'Derived from mapping_type'),
        'medals_per_million': ('total / (population_year / 1e6); blank when not comparable or no population', 'Derived'),
        'medals_per_billion_gdp': ('total / (gdp_year / 1e9); blank when not comparable or no GDP', 'Derived'),
        'rank_per_million': ('Rank inside the Games by medals_per_million', 'Derived'),
        'rank_per_billion_gdp': ('Rank inside the Games by medals_per_billion_gdp', 'Derived'),
    },
    'team_mapping.csv': {
        'team_name': ('Distinct cleaned team name (one row per team)', 'Derived: cleaned from the Wikipedia medal table team cell'),
        'team_raw_example': ('One raw spelling of this team', 'Raw: Wikipedia medal table team cell'),
        'n_rows': ('Number of medal rows with this team name', 'Derived'),
        'games_years_seen': ('Games years in which the team appears', 'Derived'),
        'mapping_method': ('exact_name / curated_alias / fuzzy / fuzzy_rejected / unmapped', 'Derived: team mapping (src/team_mapping.py)'),
        'confidence': ('Mapping confidence, 0-100', 'Derived: team mapping (src/team_mapping.py)'),
        'reviewed': ('True when the mapping decision has been reviewed', 'Derived: team mapping (src/team_mapping.py)'),
        'note': ('Reason for the mapping decision', 'Derived: team mapping (src/team_mapping.py)'),
        'fuzzy_candidate': ('Closest country name by string similarity', 'Derived: team mapping (src/team_mapping.py)'),
        'fuzzy_score': ('Similarity score of that candidate, 0-100', 'Derived: team mapping (src/team_mapping.py)'),
        'fuzzy_decision': ('accepted / not_needed / reviewed_unmapped / rejected_after_review / below_threshold_needs_review', 'Derived: team mapping (src/team_mapping.py)'),
    },
}


def column_description(dataset: str, column: str) -> tuple[str, str]:
    """Description and source of a final column; a column without an entry stops the run."""
    entry = DATASET_COLUMNS.get(dataset, {}).get(column) or SHARED_COLUMNS.get(column)
    if entry is None:
        raise KeyError(f"no data dictionary entry for {dataset}:{column}")
    return entry


def publish_datasets(ctx: dict[str, Any], cfg: dict[str, Any], logger: logging.Logger) -> dict[str, pd.DataFrame]:
    medals = ctx["medals"][FINAL_MEDAL_COLUMNS].copy()
    medals = medals.rename(columns={"total_calc": "total_medals"})
    countries = ctx["countries"].copy()
    indicators = ctx["indicators"].copy()
    efficiency = ctx["efficiency_ranking"].copy()
    mapping = ctx["mapping"].copy()

    final_dir = ROOT / cfg["paths"]["final"]
    datasets = {
        "olympic_medals.csv": medals,
        "countries.csv": countries,
        "indicators_country_year.csv": indicators,
        "efficiency_ranking.csv": efficiency,
        "team_mapping.csv": mapping,
    }
    for name, df in datasets.items():
        _write_csv(df, final_dir / name)
    logger.info("final datasets written: %s", ", ".join(datasets))

    # data dictionary
    dictionary_rows = []
    for name, df in datasets.items():
        for col in df.columns:
            desc, source = column_description(name, col)
            dictionary_rows.append({"dataset": name, "column": col, "dtype": str(df[col].dtype),
                                    "description": desc, "source": source})
    dictionary = pd.DataFrame(dictionary_rows)
    _write_csv(dictionary, final_dir / "data_dictionary.csv")
    return datasets | {"data_dictionary.csv": dictionary}


def publish_app_data(ctx: dict[str, Any], datasets: dict[str, pd.DataFrame], figures: list[dict[str, str]],
                     validation: pd.DataFrame, cfg: dict[str, Any], logger: logging.Logger) -> None:
    app_dir = ROOT / cfg["paths"]["app_data"]
    medals = datasets["olympic_medals.csv"]
    efficiency = datasets["efficiency_ranking.csv"]
    recent = int(cfg["project"]["twist"]["recent_games_year"])
    case_code = cfg["project"]["twist"]["case_study_country"]

    medals_slim = medals.copy()
    medals_slim["total"] = medals_slim["total_medals"]
    medals_slim = medals_slim[[
        "games_year", "games_label", "team_raw", "team_name", "mapped_cca3", "mapped_country",
        "country_name", "mapping_type", "region", "subregion", "flag_emoji", "host_marker",
        "rank_official", "gold", "silver", "bronze", "total", "population_year", "gdp_year",
        "has_current_country", "source_file"]]
    _write_json(app_dir / "medals.json", medals_slim.to_dict(orient="records"))
    _write_json(app_dir / "countries.json", datasets["countries.csv"].to_dict(orient="records"))
    _write_json(app_dir / "indicators.json", datasets["indicators_country_year.csv"].to_dict(orient="records"))
    _write_json(app_dir / "efficiency.json", efficiency.to_dict(orient="records"))
    _write_json(app_dir / "mapping.json", datasets["team_mapping.csv"].to_dict(orient="records"))
    _write_json(app_dir / "dictionary.json", datasets["data_dictionary.csv"].to_dict(orient="records"))
    _write_json(app_dir / "egypt.json", {
        "country": case_code,
        "label": cfg["project"]["twist"]["case_study_label"],
        "by_games": ctx["egypt_by_games"].to_dict(orient="records"),
        "total_medals": int(ctx["egypt_by_games"]["total"].sum()),
        "gold": int(ctx["egypt_by_games"]["gold"].sum()),
        "silver": int(ctx["egypt_by_games"]["silver"].sum()),
        "bronze": int(ctx["egypt_by_games"]["bronze"].sum()),
        "games_with_medals": int(len(ctx["egypt_by_games"])),
        "best_games": int(ctx["egypt_by_games"].sort_values("total").iloc[-1]["games_year"]) if len(ctx["egypt_by_games"]) else None,
    })
    _write_json(app_dir / "validation.json", validation.to_dict(orient="records"))
    _write_json(app_dir / "figures.json", figures)
    _write_json(app_dir / "reports.json", [{"file": k, "title": v} for k, v in REPORT_TITLES.items()])

    recent_eff = efficiency[(efficiency["games_year"] == recent) & (efficiency["total"] > 0)]
    top_medals = recent_eff.nlargest(8, "total")[["country_name", "total", "gold", "flag_emoji"]]
    summary = {
        "generated_at_utc": _snapshot_stamp(cfg),
        "title": cfg["app"]["title"],
        "project": cfg["project"]["name"],
        "twist": cfg["project"]["twist"],
        "row_counts": {
            "medals_final": int(len(medals)),
            "medals_rejected": int(len(ctx["medals_rejected"])),
            "games": int(medals["games_year"].nunique()),
            "countries": int(len(datasets["countries.csv"])),
            "efficiency_rows": int(len(efficiency)),
            "indicator_rows": int(len(datasets["indicators_country_year.csv"])),
        },
        "games": sorted(int(y) for y in medals["games_year"].unique()),
        "regions": sorted(medals["region"].dropna().unique().tolist()),
        "top_medals_recent": top_medals.to_dict(orient="records"),
        "top_efficiency_recent": recent_eff.nlargest(8, "medals_per_million")[
            ["country_name", "medals_per_million", "total", "flag_emoji"]].to_dict(orient="records"),
        "validation": {"total": int(len(validation)), "passed": int(validation["passed"].sum())},
        "sources": [
            {"name": "Wikipedia medal tables", "url": cfg["sources"]["wikipedia"]["base_url"], "kind": "web scrape"},
            {"name": "Country metadata", "url": cfg["sources"]["countries"]["url"], "kind": "API/file (REST Countries equivalent)"},
            {"name": "World Bank", "url": "https://data.worldbank.org/", "kind": "bulk CSV + API"},
        ],
        "figures": figures,
        "reports": [{"file": k, "title": v} for k, v in REPORT_TITLES.items()],
    }
    _write_json(app_dir / "summary.json", summary)
    logger.info("app data written to %s", cfg["paths"]["app_data"])


# --------------------------------------------------------------------------------------
# reports
# --------------------------------------------------------------------------------------
def _missing_share(df: pd.DataFrame) -> pd.DataFrame:
    share = (df.isna().mean() * 100).sort_values(ascending=False)
    return pd.DataFrame({"column": share.index, "missing_%": share.values})


def write_validation_report(validation: pd.DataFrame, cfg: dict[str, Any]) -> None:
    reports = ROOT / cfg["paths"]["reports"]
    reports.mkdir(parents=True, exist_ok=True)
    summary = f"**{int(validation['passed'].sum())} / {len(validation)} checks passed.**\n"
    body = f"""# Validation report

{summary}

{md_table(validation[['check', 'description', 'passed', 'failing_rows', 'detail']], max_rows=50)}
"""
    (reports / "validation_report.md").write_text(body, encoding="utf-8")


def publish_reports(ctx: dict[str, Any], datasets: dict[str, pd.DataFrame], validation: pd.DataFrame,
                    figures: list[dict[str, str]], cfg: dict[str, Any], logger: logging.Logger) -> None:
    reports = ROOT / cfg["paths"]["reports"]
    reports.mkdir(parents=True, exist_ok=True)
    medals = datasets["olympic_medals.csv"]
    countries = datasets["countries.csv"]
    indicators = datasets["indicators_country_year.csv"]
    mapping = datasets["team_mapping.csv"]
    efficiency = datasets["efficiency_ranking.csv"]

    # ---------------- source evaluation ----------------
    manifest = pd.read_csv(ROOT / cfg["paths"]["raw"] / "MANIFEST.csv")
    count_files = manifest.groupby("source").size()
    source_md = f"""# Source evaluation

Project: **{cfg['project']['name']}** - personal twist parameter: case-study country
**{cfg['project']['twist']['case_study_label']} ({cfg['project']['twist']['case_study_country']})**, recent Games
**{cfg['project']['twist']['recent_games_year']}**.

Scores are 1 (weak) to 5 (strong).

| Source | Reliability | Readability | Cleanliness | Longevity | What it gives us |
|---|---|---|---|---|---|
| Wikipedia medal tables (web scrape) | 4 | 2 | 3 | 5 | Medal counts per Games and team, ranks, host markers |
| Country metadata (REST Countries equivalent) | 5 | 4 | 4 | 3 | ISO codes, region, subregion, capital, flag, Arabic name |
| World Bank (bulk CSV + country API) | 5 | 3 | 4 | 5 | Population and GDP per country-year, income level |

## Wikipedia medal tables
- **Reliability:** stable pages, one per Summer Games; vandalism is possible but the tables are widely watched.
- **Readability:** the hard source. Two header layouts (`Nation` vs `NOC`), rowspan cells for tied ranks,
  host markers (`*`), medal-change markers (`‡`), footnotes (`[ A ]`), and a summary row at the bottom.
- **Cleanliness:** good once the main table is selected, but team names changed over time (Soviet Union,
  Unified Team, ROC, United Team of Germany, United Arab Republic, ...).
- **Longevity:** very high; old pages stay available. We cache every page once and never re-download.
- **Ethics:** robots.txt checked and stored, descriptive User-Agent with contact, 1 second between requests,
  one download per page.

## Country metadata
- The course link `restcountries.com/v3.1` was **retired during the project** (the service now requires an API
  key and returns a deprecation error). Following the "dead source" rule we switched to the equivalent
  open dataset that REST Countries itself was built from (`mledoze/countries` on GitHub), which has the same
  nested `name` object, `cca2/cca3/ccn3` codes, region, subregion, capital, currencies and flag emoji.
- **Defects:** nested name fields, no population for some records (we take population from the World Bank),
  Kosovo stored as `UNK` (normalised to `XKX`), and some territories that never compete at the Olympics.
- The replacement is one static file, so it cannot be asked for only some fields (the retired API could, with
  `?fields=`). The fields listed in `config.yaml` (`sources.countries.fields`) are projected after loading.

## World Bank
- **Reliability:** official, well maintained, free.
- **Readability:** bulk CSV zips start with metadata lines, then have one column per year (1960-2025).
- **Cleanliness:** values are empty strings for missing years, and the file mixes real economies with regional
  aggregates ("Africa Eastern and Southern", "World", ...). Aggregates are removed using the country API.
- **Longevity:** very high. The country API is also paginated (100 records per page) and gives income level.
- **Limitation:** the data starts in 1960, so Games before 1960 cannot get population/GDP.

Raw snapshots: **{len(manifest)} files** ({count_files.to_dict()}), each with a SHA-256 hash in `data/raw/MANIFEST.csv`.
"""
    (reports / "source_evaluation.md").write_text(source_md, encoding="utf-8")

    # ---------------- data quality ----------------
    medal_cols = ["gold", "silver", "bronze", "total_medals", "rank_official", "mapped_cca3",
                  "country_name", "population_year", "gdp_year"]
    coverage_by_year = medals.groupby("games_year").agg(
        teams=("team_name", "size"),
        with_population=("population_year", lambda s: int(s.notna().sum())),
        with_gdp=("gdp_year", lambda s: int(s.notna().sum())),
        medals=("total_medals", "sum"),
    ).reset_index()
    threshold = cfg["cleaning"]["fuzzy_match_threshold"]
    fuzzy_counts = mapping["fuzzy_decision"].value_counts()
    fuzzy_review = mapping[mapping["fuzzy_decision"] != "not_needed"].nlargest(10, "fuzzy_score")[
        ["team_name", "fuzzy_candidate", "fuzzy_score", "fuzzy_decision"]]
    quality_md = f"""# Data quality report

Generated by the pipeline from raw snapshots retrieved up to {_snapshot_stamp(cfg)}.

## Row counts

| Dataset | Rows | Columns |
|---|---|---|
| Olympic medals (final) | {len(medals):,} | {medals.shape[1]} |
| Countries (final) | {len(countries):,} | {countries.shape[1]} |
| Indicators country-year (final) | {len(indicators):,} | {indicators.shape[1]} |
| Efficiency ranking | {len(efficiency):,} | {efficiency.shape[1]} |
| Team mapping | {len(mapping):,} | {mapping.shape[1]} |

## Missingness in the final medal dataset

{md_table(_missing_share(medals).head(15))}

The two structural gaps are **population/GDP before 1960** (the World Bank series start in 1960) and
**historical teams with no current country** (kept in the dataset, flagged with `has_current_country = False`).

## Missing-value policy (written rule, applied by the pipeline)

| Table | Rule | Effect |
|---|---|---|
| Medals | Team and medal fields must parse, otherwise the row is rejected with a reason | {len(ctx["medals_rejected"])} rows rejected with a reason, none silently dropped |
| Historical teams | A team with no current country is kept and flagged `has_current_country = False`; only country rankings exclude it | {int(mapping["mapped_cca3"].isna().sum())} teams stay in the medal table |
| Population / GDP | World Bank blanks are structural missing: kept as NaN, never imputed; zero/negative values rejected | Efficiency metrics are blank, not zero |
| Country metadata | ISO3 and common name are required | {len(ctx["countries_rejected"])} rejected |
| Efficiency | Division is guarded: no population/GDP means no metric | No infinite values |

No value is filled from another year, another country or an average.

## Duplicates

- medal rows duplicated per Games and team: **{int(medals.duplicated(subset=['games_year', 'team_name']).sum())}**
- country rows duplicated per ISO3: **{int(countries['cca3'].duplicated().sum())}**
- indicator rows duplicated per country-year: **{int(indicators.duplicated(subset=['cca3', 'year']).sum())}**

## Fuzzy matching review

Threshold: **{threshold}%** (`config.yaml`). A best fuzzy candidate is computed for **all {len(mapping)}** historical
team names, even when an exact match or curated alias already wins, so the decision is explicit:

| Decision | Rows |
|---|---|
{chr(10).join(f"| {k} | {v} |" for k, v in fuzzy_counts.items())}

Fuzzy matching decided **{int((mapping["fuzzy_decision"] == "accepted").sum())}** team(s): {", ".join(mapping.loc[mapping["fuzzy_decision"] == "accepted", "team_name"]) or "none"}. A score below the threshold
is never guessed: the team stays unmapped and the validation gate stops the run.
`not_needed` means an exact name or curated alias already resolved the team; `reviewed_unmapped` means the team is
multinational or multi-successor and was deliberately left without a country; `rejected_after_review` means the
candidate was above the threshold but a human overruled it (for example Australasia also represents New Zealand).
The highest-scoring names where fuzzy was the deciding factor:

{md_table(fuzzy_review)}

## Ranges and sanity checks

| Column | Min | Max | Sum |
|---|---|---|---|
| gold | {medals['gold'].min():.0f} | {medals['gold'].max():.0f} | {medals['gold'].sum():.0f} |
| silver | {medals['silver'].min():.0f} | {medals['silver'].max():.0f} | {medals['silver'].sum():.0f} |
| bronze | {medals['bronze'].min():.0f} | {medals['bronze'].max():.0f} | {medals['bronze'].sum():.0f} |
| total medals | {medals['total_medals'].min():.0f} | {medals['total_medals'].max():.0f} | {medals['total_medals'].sum():.0f} |
| population | {indicators['population'].min():,.0f} | {indicators['population'].max():,.0f} | - |
| GDP (US$) | {indicators['gdp'].min():,.0f} | {indicators['gdp'].max():,.0f} | - |

- `total_reported == gold + silver + bronze` fails for **{int((medals['total_discrepancy'] != 0).sum())}** rows.
- Medal rows with an indicator match: **{int(medals['population_year'].notna().sum()):,} / {len(medals):,}**
  ({medals['population_year'].notna().mean() * 100:.1f}%). Unmatched rows are pre-1960 Games
  ({int((medals.loc[medals['population_year'].isna(), 'games_year'] < 1960).sum())} rows),
  teams with no current country, or countries the World Bank does not report (e.g. Taiwan).
- Country dimension: {countries['region'].nunique()} regions, {countries['subregion'].nunique()} subregions,
  {int(countries['name_ar'].notna().sum())} Arabic names available.

## Coverage by Games

{md_table(coverage_by_year, max_rows=40)}

## Plots

![Missing values before and after cleaning](figures/fig1_missing_before_after.png)

![Main numeric column before and after cleaning](figures/fig5_total_before_after.png)
"""
    (reports / "data_quality_report.md").write_text(quality_md, encoding="utf-8")

    # ---------------- cleaning changelog ----------------
    raw_medals = ctx["medals_raw"]
    marked = int((raw_medals["team_raw"] != raw_medals["team_name"]).sum())
    mapping_changed = mapping[mapping["mapping_type"].isin(["successor", "renamed"])]
    changed = raw_medals[raw_medals["team_raw"].astype(str) != raw_medals["team_name"].astype(str)]
    example_before = changed["team_raw"].iloc[0] if len(changed) else "France *‡"
    example_after = changed["team_name"].iloc[0] if len(changed) else "France"
    rejected_medals = ctx["medals_rejected"]
    summaries = rejected_medals[rejected_medals["reject_reason"] == "summary_total_row"]
    # tied ranks: every row after the first with the same rank had no rank cell of its own
    ranked = ctx["medals_kept"].dropna(subset=["rank_official"])
    tied_rows = int(ranked.duplicated(subset=["games_year", "rank_official"]).sum())
    kosovo_rows = int((countries["cca3"] == "XKX").sum())
    changelog = pd.DataFrame([
        {"step": "parse_wikipedia", "column": "team_raw -> team_name",
         "rule": "strip host marker *, medal-change marker ‡, dagger † and [footnotes]",
         "rows_affected": marked, "before_example": example_before, "after_example": example_after},
        {"step": "parse_wikipedia", "column": "row_kind",
         "rule": "summary 'Totals' rows moved to rejected with reason summary_total_row",
         "rows_affected": int((ctx["medals_rejected"]["reject_reason"] == "summary_total_row").sum()),
         "before_example": str(summaries["team_raw"].iloc[-1]) if len(summaries) else "", "after_example": "rejected: summary_total_row"},
        {"step": "parse_wikipedia", "column": "rank_official",
         "rule": "rowspan cells expanded (tied ranks) instead of dropping the row",
         "rows_affected": tied_rows, "before_example": "row without a rank cell (skipped)", "after_example": "row kept with the tied rank"},
        {"step": "clean_countries", "column": "cca3", "rule": "normalise Kosovo UNK -> XKX (REST Countries code)",
         "rows_affected": kosovo_rows, "before_example": "UNK", "after_example": "XKX"},
        {"step": "clean_worldbank", "column": "country_code",
         "rule": "remove regional aggregates (World, Arab World, ...) using the country API",
         "rows_affected": int(ctx["wb_rejected"]["reject_reason"].eq("regional_aggregate").sum()),
         "before_example": "Africa Eastern and Southern", "after_example": "rejected: regional_aggregate"},
        {"step": "clean_worldbank", "column": "value",
         "rule": "empty cells are structural missing (kept as NaN, never imputed); non-positive values rejected",
         "rows_affected": int(ctx["wb_rejected"]["reject_reason"].eq("non_positive_value").sum()),
         "before_example": "(blank)", "after_example": "NaN, excluded from efficiency metrics"},
        {"step": "team_mapping", "column": "team_name -> mapped_cca3",
         "rule": "reviewed mapping of historical teams (successors and renames kept in the original name)",
         "rows_affected": int(mapping_changed["n_rows"].sum()),
         "before_example": "Soviet Union / United Arab Republic",
         "after_example": "RUS / EGY (team_name kept)"},
        {"step": "integrate", "column": "mapped_cca3",
         "rule": "unmapped historical/multinational teams are kept and flagged, not deleted",
         "rows_affected": int(medals["mapped_cca3"].isna().sum()),
         "before_example": "Yugoslavia", "after_example": "kept, has_current_country=False"},
        {"step": "transform", "column": "games_date_utc / indicator_date_utc",
         "rule": "explicit year formats converted to UTC (Games reference 1 July; annual indicators 31 December)",
         "rows_affected": len(medals), "before_example": "2024", "after_example": "2024-07-01T00:00:00Z"},
    ])
    _write_csv(changelog, reports / "cleaning_changelog.csv")

    # ---------------- integration report ----------------
    merge_df = pd.DataFrame(ctx["merge_stats"])
    unmapped = mapping[mapping["mapped_cca3"].isna()][["team_name", "mapping_type", "n_rows", "note"]]
    unmatched_teams = medals[medals["country_name"].isna()].groupby("team_name").size().reset_index(name="medal_rows")
    no_medal_countries = countries[~countries["cca3"].isin(medals["mapped_cca3"].dropna())]["name_common"]
    multi_identity = (medals[medals["mapped_cca3"].notna()]
                      .groupby(["games_year", "mapped_cca3", "mapped_country"])
                      .agg(team_rows=("team_name", "nunique"), teams=("team_name", lambda s: ", ".join(sorted(set(s)))),
                           medals=("total_medals", "sum"))
                      .reset_index())
    multi_identity = multi_identity[multi_identity["team_rows"] > 1]
    integ_md = f"""# Integration report

Every merge records key cardinality and match counts before/after.

{md_table(merge_df.drop(columns=['left_key_unique']).rename(columns={'right_key_unique': 'right_key_unique', 'matched_keys': 'matched_keys', 'left_only_keys': 'left_only_keys', 'right_only_keys': 'right_only_keys'}))}

Key reads:
- **medals_to_mapping:** every one of the {merge_df.loc[merge_df['merge'] == 'medals_to_mapping', 'left_rows'].iloc[0]:,} medal rows matched exactly one mapping row (right key unique = {merge_df.loc[merge_df['merge'] == 'medals_to_mapping', 'right_key_unique'].iloc[0]}).
- **medals_to_countries:** {merge_df.loc[merge_df['merge'] == 'medals_to_countries', 'matched_rows'].iloc[0]:,} rows matched a country code; the rest are teams with no current country (kept).
- **medals_to_indicators (main merge):** {merge_df.loc[merge_df['merge'] == 'medals_to_indicators', 'matched_rows'].iloc[0]:,} rows matched a country-year indicator. Unmatched rows are pre-1960 Games (World Bank starts 1960) or unmapped teams. Many indicator rows have no medal (most countries never win).
- **countries_to_wb_metadata:** {merge_df.loc[merge_df['merge'] == 'countries_to_wb_metadata', 'matched_rows'].iloc[0]} countries matched the World Bank metadata for income level.

## Teams with no current country (kept in the dataset)

{md_table(unmapped)}

## Medal rows whose team has no country match

{md_table(unmatched_teams)}

## Same current country twice in one Games

The uniqueness check is on the **original team identity**. After mapping, a Games can have two rows for
one current country (for example East and West Germany). The efficiency table aggregates them by country
and Games, and flags rows that include a historical successor team.

{md_table(multi_identity)}

## Country codes in the dimension with no medals

{len(no_medal_countries)} countries: {', '.join(no_medal_countries.head(20))}{'...' if len(no_medal_countries) > 20 else ''}
"""
    (reports / "integration_report.md").write_text(integ_md, encoding="utf-8")

    # ---------------- validation report ----------------
    write_validation_report(validation, cfg)

    # ---------------- visualization notes ----------------
    notes = "\n\n".join(
        f"## {fig['title']}\n\n![{fig['title']}](figures/{fig['file']})\n\n{fig['finding']}" for fig in figures)
    (reports / "visualization_notes.md").write_text(
        "# Visualization notes\n\nAll six figures are produced by the pipeline with pandas plotting "
        "and saved to `reports/figures/`.\n\n" + notes + "\n", encoding="utf-8")
    logger.info("reports written")


# --------------------------------------------------------------------------------------
# README
# --------------------------------------------------------------------------------------
def publish_readme(ctx: dict[str, Any], datasets: dict[str, pd.DataFrame], validation: pd.DataFrame,
                   figures: list[dict[str, str]], cfg: dict[str, Any], logger: logging.Logger) -> None:
    medals = datasets["olympic_medals.csv"]
    mapping = datasets["team_mapping.csv"]
    efficiency = datasets["efficiency_ranking.csv"]
    figure_list = "\n".join(
        f"- **{fig['title']}** (`reports/figures/{fig['file']}`) - {fig['finding']}" for fig in figures)
    val_view = validation[["check", "passed", "failing_rows"]].copy()
    val_view["status"] = val_view["passed"].map({True: "PASS", False: "FAIL"})
    val_view = val_view.drop(columns=["passed"]).rename(columns={"failing_rows": "failing rows"})
    tokens = {
        "VALIDATION_PASSED": int(validation["passed"].sum()),
        "VALIDATION_TOTAL": len(validation),
        "MEDALS": f"{len(medals):,}",
        "COLUMNS": medals.shape[1],
        "GAMES": medals["games_year"].nunique(),
        "COUNTRIES": len(datasets["countries.csv"]),
        "INDICATOR_ROWS": f"{len(datasets['indicators_country_year.csv']):,}",
        "EFFICIENCY_ROWS": f"{len(efficiency):,}",
        "MAPPING_ROWS": len(mapping),
        "UNMAPPED_TEAMS": int(mapping["mapped_cca3"].isna().sum()),
        "FUZZY_THRESHOLD": cfg["cleaning"]["fuzzy_match_threshold"],
        "FUZZY_ACCEPTED": ", ".join(mapping.loc[mapping["fuzzy_decision"] == "accepted", "team_name"]) or "none",
        "TWIST_LABEL": cfg["project"]["twist"]["case_study_label"],
        "TWIST_COUNTRY": cfg["project"]["twist"]["case_study_country"],
        "HOST": cfg["app"]["host"],
        "PORT": cfg["app"]["port"],
        "REPO_URL": cfg["project"]["repo_url"],
        "WEBSITE_URL": cfg["project"]["website_url"],
        "RAW_FILES": len(pd.read_csv(ROOT / cfg["paths"]["raw"] / "MANIFEST.csv")),
        "GENERATED_AT": _snapshot_stamp(cfg),
        "FIGURE_LIST": figure_list,
        "VALIDATION_TABLE": md_table(val_view, max_rows=30),
    }
    template = (ROOT / "src" / "readme_template.md").read_text(encoding="utf-8")
    for key, value in tokens.items():
        template = template.replace(f"@@{key}@@", str(value))
    (ROOT / "README.md").write_text(template, encoding="utf-8")
    logger.info("README written from template (%s tokens)", len(tokens))
