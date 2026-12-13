<div align="center">

# Olympic Medals Studio

**30 Summer Games · 3 heterogeneous public sources · 1 tidy dataset · 19 automated checks**

[![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)](https://python.org)
[![pandas](https://img.shields.io/badge/pandas-3.1-150458?logo=pandas&logoColor=white)](https://pandas.pydata.org)
[![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com)
[![Validation](https://img.shields.io/badge/validation-19%2F19-success)](#-validation)
[![Medal rows](https://img.shields.io/badge/medal%20rows-1,431-0f6b53)](#-row-counts)
[![Games](https://img.shields.io/badge/Summer%20Games-30-c2761b)](#-row-counts)
[![License](https://img.shields.io/badge/license-AGPL--3.0-blue)](LICENSE)
[![CI](https://github.com/Ahmedbakr78/olympic-medals-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/Ahmedbakr78/olympic-medals-studio/actions/workflows/ci.yml)

**[Live project site](https://ahmedbakr78.github.io/olympic-medals-studio/)** · **[Dashboard](#the-dashboard-app)** · **[Repository](https://github.com/Ahmedbakr78/olympic-medals-studio)** · **[Reports](reports/)**

</div>

> **Data Wrangling course project** - a team of six, a six-stage pipeline
> (Discovery → Integration → Cleaning → Transformation → Validation → Publishing) and a personal twist
> parameter: the case-study country **Egypt (EGY)**.
>
> **The question:** which countries win more Olympic medals than their population and wealth would suggest,
> and how has Egypt performed across the Summer Games?

<p align="center">
  <img src="reports/figures/fig2_medals_vs_gdp.png" alt="Medals against GDP, 2024, log scale" width="640">
</p>

---

## Table of contents

- [1. Question](#1-question)
- [2. Sources](#2-sources)
- [3. How to run](#3-how-to-run)
- [4. Row counts](#4-row-counts)
- [5. Key cleaning decisions](#5-key-cleaning-decisions)
- [6. Figures](#6-figures)
- [7. Limitations](#7-limitations)
- [8. Team roles](#8-team-roles)
- [Engineering dossier](#engineering-dossier)
  - [Architecture](#architecture)
  - [Data model](#data-model)
  - [Merge map](#merge-map)
  - [Validation](#validation)
  - [The dashboard app](#the-dashboard-app)
  - [Repository map](#repository-map)
  - [Reproducibility](#reproducibility)
  - [Provenance & raw data](#provenance--raw-data)
  - [Sources](#sources)
  - [License & citation](#license--citation)

---

## 1. Question

Which countries win more Olympic medals than their size and wealth would suggest, and how has
Egypt performed across the Summer Games? The dataset answers this per Games, per country and per
year, using population and GDP as the comparison base.

## 2. Sources

| Source | Contains | Main defects |
|---|---|---|
| [Wikipedia medal tables](https://en.wikipedia.org/wiki) - one page per Summer Games, scraped | Medals by Games and team, ranks, host markers | Two table layouts, rowspan ties, footnotes/markers, renamed teams |
| Country metadata ([REST Countries equivalent](https://raw.githubusercontent.com/mledoze/countries/master/countries.json)) | ISO codes, region, subregion, capital, flag, Arabic name | Nested name fields, Kosovo as UNK, territories |
| [World Bank](https://data.worldbank.org/) population and GDP - bulk CSV + country API | Population/GDP per country-year, income level | Metadata lines, one column per year, regional aggregates, data only from 1960 |

The original REST Countries v3.1 endpoint was retired mid-semester (it now requires an API key), so the team
switched to the equivalent upstream dataset and documented the switch. See
[`reports/source_evaluation.md`](reports/source_evaluation.md) for reliability, readability, cleanliness and
longevity scores per source.

## 3. How to run

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run.sh                 # the whole pipeline from saved raw data (offline)
./serve.sh               # dashboard at http://127.0.0.1:9341
```

`./run.sh --download` fetches the raw snapshots once when they are missing (network needed).
After that the pipeline reads the dated raw snapshots and cached pages and never touches the live sites.

Useful options:

| Command | What it does |
|---|---|
| `./run.sh` | full pipeline, offline |
| `./run.sh --download` | fetch missing raw snapshots, then run |
| `./run.sh --stage clean` | stop after a stage |
| `./run.sh --stage validate` | re-run validation from saved data |
| `./run.sh --stage figures` | re-draw the six figures only |
| `./run.sh --stage publish` | rebuild reports, README and app data |
| `./serve.sh` | start the dashboard |
| `.venv/bin/python -m unittest discover -s tests -t .` | 26 unit tests |

## 4. Row counts

| Source | Raw rows | Rejected | Kept / used |
|---|---|---|---|
| Wikipedia medal tables (30 Games) | 1,461 | 30 summary rows | 1,431 medal rows |
| Country metadata | 250 | 0 | 250 countries |
| World Bank population (country-year cells) | 17,556 | 3,234 aggregates | 14,322 |
| World Bank GDP (country-year cells) | 17,556 | 3,234 aggregates | 14,322 |
| Indicator table after reshaping | - | - | 14,292 country-year rows |

Raw rows reconcile with final plus rejected rows: **1,461 = 1,431 + 30** for Wikipedia and
**17,556 = 14,322 + 3,234** per World Bank indicator. Rejected rows live in `data/rejected/` with a
`reject_reason`, never deleted. The final medal dataset has **1,431 rows and 25 columns**.

## 5. Key cleaning decisions

1. **Main table selection:** the first table with Gold/Silver/Bronze/Total and a team column; two layout
   parsers (`rank_nation`, `rank_noc`) return identical columns.
2. **Keep every row:** header rows are skipped, but summary and malformed rows are kept and rejected with a
   reason, so nothing disappears silently. Tied ranks (rowspan cells) are expanded, not dropped.
3. **Markers stripped, originals kept:** `*` host, `‡`/`†` medal changes and `[ A ]` footnotes are removed from
   `team_name`; `team_raw` and `host_marker` keep the evidence.
4. **Reviewed historical mapping:** each renamed/historical team maps to a current ISO3 with a documented
   reason; the original name is never replaced. Multi-successor teams (Yugoslavia, Czechoslovakia,
   Australasia) are left unmapped by policy instead of guessing, and are listed with a reason. Uniqueness is
   checked on the original team; a current country can appear twice in one Games (East + West Germany) and is
   aggregated for efficiency.
5. **Missing-value policy:** no imputation. World Bank blanks stay NaN and are excluded from efficiency
   metrics; medal rows without population/GDP are kept. Pre-1960 Games have no indicators.
6. **Aggregates removed:** World Bank regional totals are identified through the country API and moved to
   rejected (not filtered away).
7. **Fuzzy matching is bounded and visible:** it has a 75% threshold (`config.yaml`), and a best
   candidate is logged for every one of the 166 historical names. It decided Macedonia, Turkey;
   the curated table overrules it where needed (Australasia → Australia scores 90% but also represents New Zealand).
8. **Explicit UTC dates:** Games years become `YYYY-07-01T00:00:00Z` reference instants; annual indicators
   become 31 December UTC; invalid dates are logged.

## 6. Figures

All six figures are produced by the pipeline with pandas plotting and saved to `reports/figures/`.
Each has a one-to-two sentence finding in [`reports/visualization_notes.md`](reports/visualization_notes.md).

- **Missing values per column, before and after cleaning** (`reports/figures/fig1_missing_before_after.png`) - Exact-name matching left 16% of rows without a country code; after cleaning only 3% remain (teams with no current country).
- **Medals against GDP, 2024 (log scale)** (`reports/figures/fig2_medals_vs_gdp.png`) - Across 87 medal-winning countries in 2024, GDP and medals have a rank correlation of 0.65: richer countries tend to win more, but the spread is wide - United States leads the medal table while several smaller economies sit far above the trend line. The x-axis is logarithmic because GDP spans several orders of magnitude, so equal horizontal distances are equal percentage differences.
- **Top 15 countries by medals per million people, 2024** (`reports/figures/fig3_top15_per_million.png`) - Grenada leads 2024 with 17.06 medals per million people, ahead of Dominica (15.10).
- **Egypt medals at every Summer Games** (`reports/figures/fig4_egypt_medals.png`) - Egypt won 41 medals in 12 of 30 Games, with a best of 6 in 2020; zero bars are Games without a medal, including those not attended. The 1960 medals were won as the United Arab Republic.
- **Main numeric column before and after cleaning** (`reports/figures/fig5_total_before_after.png`) - Raw rows include the tournament summary rows (maximum 1,080 medals); after cleaning the median stays 5 but the largest real team total is 248, so the summary row is the only extreme outlier removed.
- **Rows matched in the main merge versus one source only** (`reports/figures/fig6_main_merge.png`) - 1,060 medal rows matched a population/GDP row; 371 medal rows had no indicator (mostly pre-1960 Games) and 13,236 indicator rows had no medal.

## 7. Limitations

- World Bank indicators start in 1960, so the 13 Games before 1960 have no population/GDP.
- Taiwan has no World Bank series, so Chinese Taipei medal rows stay without indicators.
- GDP is nominal current US$ and population is annual; the Olympics happen mid-year, so the match is by
  calendar year, not exact date. The 2020 Games were held in 2021 but keep their official edition year (2020).
- Historical teams mapped to successors create continuity choices (e.g. Soviet Union → Russia). The mapping is
  documented and flagged; efficiency aggregates can mix teams that competed separately.
- Country-Games rows that include a successor or defunct team have `efficiency_comparable = False` and get no
  per-capita or per-GDP metric, because today's population and GDP do not describe the historical team.
- Wikipedia tables may omit teams with no medals, so the dataset is medallists only - it cannot tell participation.
- Medal reallocations (doping) are taken as the current Wikipedia state; `‡` markers flag changed totals.
- 10 teams have no current country and are excluded from country rankings but kept in the medal table.

## 8. Team roles

| Member | Role | Files owned |
|---|---|---|
| 1 | Files and profiling lead | `src/fetch_*.py`, `src/provenance.py`, `data/raw/`, `reports/data_quality_report.md` |
| 2 | API and integration lead | `src/integrate.py`, `reports/integration_report.md` |
| 3 | Scraping and text lead | `src/clean_wikipedia.py`, `src/team_mapping.py`, `src/text_features.py` |
| 4 | Cleaning lead | `src/clean_*.py`, `data/rejected/`, `reports/cleaning_changelog.csv` |
| 5 | Dates and transformation lead | `src/dates.py`, `src/transform.py`, `src/analyze.py`, `src/figures.py`, `reports/figures/` |
| 6 | Validation and publishing lead | `src/validation.py`, `src/publish.py`, `src/pipeline.py`, `app/`, `README.md` |

---

# Engineering dossier

## Architecture

```mermaid
flowchart LR
  subgraph RAW["Raw sources - public links"]
    W["Wikipedia medal tables<br/>30 Games · HTML pages"]
    C["Country metadata<br/>JSON · REST Countries equivalent"]
    B["World Bank<br/>population + GDP zips<br/>paginated country API"]
  end

  subgraph ING["Ingestion · src/fetch_*.py"]
    PC["PoliteClient<br/>30s timeout · 3 retries · 1.5x backoff<br/>1s delay · robots.txt · disk cache"]
  end

  subgraph PIPE["Pipeline · src/pipeline.py"]
    CL["Clean<br/>2 layouts · markers · rejects"]
    MP["Team mapping<br/>166 names · reviewed"]
    TR["Transform<br/>tidy reshape · UTC dates"]
    IN["Integrate<br/>4 cardinality-checked merges"]
    AN["Analyse<br/>efficiency · Egypt"]
    VA["Validate<br/>19 checks · hard gate"]
    PU["Publish<br/>6 figures · reports · README · app data"]
  end

  RAW --> PC
  PC --> CL --> MP --> TR --> IN --> AN --> VA
  VA -->|all pass| PU
  VA -->|any fail| STOP["Exit code 1<br/>no publication"]
```

## Data model

```mermaid
erDiagram
    GAMES {
        int games_year PK
        string games_label
        datetime games_date_utc
    }
    COUNTRY {
        string cca3 PK
        string cca2
        string name_common
        string name_ar
        string region
        string subregion
        string capital
        string flag_emoji
    }
    INDICATOR {
        string cca3 FK
        int year FK
        float population
        float gdp
        datetime indicator_date_utc
    }
    TEAM_MAPPING {
        string team_name PK
        string mapped_cca3 FK
        string mapping_type
        string mapping_method
        float confidence
        bool reviewed
    }
    MEDAL_ROW {
        int games_year FK
        string team_name FK
        string team_raw
        string mapped_cca3 FK
        int gold
        int silver
        int bronze
        int total_medals
        bool host_marker
        string source_file
    }

    GAMES ||--o{ MEDAL_ROW : "games_year"
    TEAM_MAPPING ||--o{ MEDAL_ROW : "team_name"
    COUNTRY ||--o{ MEDAL_ROW : "mapped_cca3"
    COUNTRY ||--o{ INDICATOR : "cca3"
    INDICATOR }o--o{ MEDAL_ROW : "cca3 + year"
```

## Merge map

```mermaid
flowchart TD
  M["Medal rows<br/>1,431"] -->|many-to-one on team_name| MAP["Team mapping<br/>166 teams"]
  MAP -->|many-to-one on mapped_cca3| C["Country dimension<br/>250 countries"]
  C -->|many-to-one on cca3 + Games year| I["Population / GDP<br/>14,292 country-years"]
  C -->|one-to-one on cca3| WB["World Bank metadata<br/>217 economies"]
  I --> E["Efficiency ranking<br/>1,386 country-Games rows"]
```

Every merge records key uniqueness, matched keys, left-only keys, right-only keys and row counts before/after
in [`reports/integration_report.md`](reports/integration_report.md).

## Run sequence

```mermaid
sequenceDiagram
  autonumber
  actor Dev as Developer
  participant Run as run.sh
  participant Pipe as src/pipeline.py
  participant Raw as Raw snapshots
  participant Val as validation.py
  participant Pub as publish.py
  Dev->>Run: ./run.sh
  Run->>Pipe: python -m src.pipeline
  Pipe->>Raw: read dated snapshots and cached pages (no network)
  Pipe->>Pipe: clean → map → transform → integrate → analyse
  Pipe->>Val: 19 checks + re-hash MANIFEST.csv
  alt every check passes
    Val-->>Pipe: PASS
    Pipe->>Pub: 6 figures · reports · README · app data
    Pub-->>Dev: exit 0
  else any check fails
    Val-->>Pipe: FAIL
    Pipe-->>Dev: exit 1, nothing published
  end
```

## Validation

**19 / 19 checks passed** - the pipeline refuses to publish if any check fails.

| check | failing rows | status |
| --- | --- | --- |
| total_equals_gold_silver_bronze | 0 | PASS |
| no_negative_medal_counts | 0 | PASS |
| unique_games_team | 0 | PASS |
| all_summer_games_present | 0 | PASS |
| games_years_in_window | 0 | PASS |
| games_dates_valid_utc | 0 | PASS |
| mapping_unique_per_team | 0 | PASS |
| mapping_reviewed | 0 | PASS |
| mapped_codes_exist | 0 | PASS |
| country_codes_unique | 0 | PASS |
| indicators_unique_country_year | 0 | PASS |
| indicators_positive | 0 | PASS |
| manifest_hashes_match | 0 | PASS |
| medal_rows_reconcile | 0 | PASS |
| indicator_rows_reconcile | 0 | PASS |
| country_rows_reconcile | 0 | PASS |
| host_markers_removed | 0 | PASS |
| required_fields_present | 0 | PASS |
| merge_right_keys_unique | 0 | PASS |

Full details: [`reports/validation_report.md`](reports/validation_report.md).
Raw files are re-hashed against `data/raw/MANIFEST.csv` in every run (raw is sacred).

## The dashboard app

A local, read-only Flask + vanilla-JS dashboard over the published data - no external assets, no tracking.

| | |
|---|---|
| **14 views** | Overview · Medals explorer · Efficiency lab · Compare builder · Egypt · Team mapping · Indicators · Data explorer · Dictionary · Validation · Figures · Reports · Features · About |
| **Builders** | live filters, sorting, pagination, column picker, top-N, year ranges, minimum medals, region, historical toggle |
| **Design** | light / dark / system themes, 6 accents, 3 densities, font scaling, reduced motion, hidden scrollbars, collapsible sidebar, searchable dropdowns |
| **Mobile** | fixed drawer sidebar, responsive tables and charts, tested at 390 px with zero horizontal overflow |
| **Extras** | command palette (⌘K), CSV export, Arabic-normalised search, figure lightbox, Markdown reader, 28 persisted settings |

<p align="center">
  <img src="docs/assets/app-overview.jpeg" alt="Dashboard overview" width="820">
</p>

Start it with `./serve.sh` and open `http://127.0.0.1:9341`.

## Repository map

```
team_XX_olympic_medals/
├── README.md                  ← this file (generated by the pipeline)
├── requirements.txt           pinned dependencies
├── config.yaml                paths, sources, windows, retries, thresholds
├── run.sh / serve.sh          one command to run the pipeline / the dashboard
├── schedule.md                cron + retry plan
├── data/
│   ├── raw/                   35 untouched snapshots + MANIFEST.csv
│   ├── interim/               per-source cleaned files
│   ├── rejected/              dropped rows, each with reject_reason
│   └── final/                 published datasets + data_dictionary.csv
├── reports/
│   ├── source_evaluation.md
│   ├── data_quality_report.md
│   ├── cleaning_changelog.csv
│   ├── integration_report.md
│   ├── validation_report.md
│   ├── visualization_notes.md
│   └── figures/               6 pipeline figures
├── src/                       one module per stage + pipeline.py + tests
├── tests/                     26 unit tests
├── notebooks/                 exploration only (pipeline never depends on them)
├── app/                       Flask dashboard (templates, static, data)
├── docs/                      GitHub Pages website
├── logs/pipeline.log          UTC timestamps, written by logging
└── schedule.md
```

## Reproducibility

Everything is deterministic and offline-first:

1. **Raw is sacred.** Dated snapshots are written once, never edited; `MANIFEST.csv` stores URL, retrieval time
   and SHA-256. The defense re-hashes two files, and the pipeline re-hashes all 35 every run.
2. **One command.** `./run.sh` rebuilds all interim, rejected and final tables from the saved raw data.
   A fresh copy of the repository rebuilt the six final datasets **byte-for-byte identical**.
3. **Traceable rows.** `python -m src.trace --random 3` follows any final row back to its raw HTML page, its
   hash, its mapping decision, its indicator row and the change-log steps that touched it.
4. **Audit trail.** Every dropped row is saved with a reason; every merge has cardinality counts; every report
   is generated by code, not typed by hand.

## Provenance & raw data

- **35 raw files** across the three sources, all hashed in [`data/raw/MANIFEST.csv`](data/raw/MANIFEST.csv).
- Ethical scraping: robots.txt checked and cached, descriptive User-Agent with contact, ≥1 second between
  requests, one download per page, every later run reads the cache.
- API hygiene: explicit timeouts, bounded retries with backoff, and pagination for the World Bank country API.

## Sources

- Wikipedia medal tables - <https://en.wikipedia.org/wiki/2024_Summer_Olympics_medal_table>
- Country metadata (REST Countries equivalent) - <https://raw.githubusercontent.com/mledoze/countries/master/countries.json>
  (original course link: <https://restcountries.com/>, retired)
- World Bank population - <https://data.worldbank.org/indicator/SP.POP.TOTL>
- World Bank GDP - <https://data.worldbank.org/indicator/NY.GDP.MKTP.CD>
- World Bank country API - <https://api.worldbank.org/v2/country>

## License & citation

Released under the [AGPL-3.0 License](LICENSE).

```bibtex
@misc{olympic_medals_studio,
  title  = {Olympic Medals Studio: Olympic Games Medals & Country Indicators},
  author = {Data Wrangling course team},
  year   = {2026},
  url    = {https://github.com/Ahmedbakr78/olympic-medals-studio},
  note   = {pandas pipeline over Wikipedia, REST Countries-equivalent metadata and World Bank data}
}}
```

<div align="center"><sub>Built with Python, pandas, BeautifulSoup, lxml, matplotlib and Flask · data snapshot 2026-12-13T14:12:41Z</sub></div>
