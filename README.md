# Olympic Medals Studio

Data Wrangling course project (Project 7, Olympic Games medals and country indicators). Case-study twist
parameter: **Egypt (EGY)**. Data snapshot: 2026-12-13T14:12:41Z.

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

Needs **Python 3.12 or newer**. The raw snapshots are committed, so a normal run is offline.

Mac / Linux (the first run creates `.venv` and installs `requirements.txt`):

```bash
./run.sh
```

Windows (from the project folder): `.\run.bat` does the same, or by hand in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m src.pipeline
```

If PowerShell refuses to run `activate`, skip it and call `.venv\Scripts\python` instead of `python`.

The options below work with `./run.sh`, `run.bat` and `python -m src.pipeline`:

| Command | What it does |
|---|---|
| `./run.sh` | full pipeline from the saved raw data |
| `./run.sh --download` | fetch only the raw snapshots that are missing (network), then run |
| `./run.sh --sample 10` | live download of 10 records per source into `data/sample/` (network); raw data is not touched |
| `./run.sh --stage figures` | re-run a late stage (`validate`, `figures` or `publish`) from the saved tables |

**Change a setting and re-run:** edit `config.yaml` (for example `project.twist.recent_games_year` or
`cleaning.fuzzy_match_threshold`), then run `./run.sh` again. It recomputes everything from raw in a few seconds.
Put the setting back and run once more, and the outputs are byte-identical to before.

**Trace rows back to raw data** (on Windows use `python`; each run picks and prints a new seed, `--seed N` repeats it):

```bash
.venv/bin/python -m src.trace --random 3
```

**Tests:**

```bash
.venv/bin/python -m unittest discover -s tests -t .
```

**Optional extra: dashboard.** `app/` is a local, read-only Flask dashboard over the published data. It is not
part of the required pipeline. Start it with `./serve.sh` after one run (Windows: `python app/server.py`) and
open `http://127.0.0.1:9341`. Ctrl-C stops it.

**If something goes wrong.** A run that stops (failed check, changed raw file, crash) changes no published file;
only `logs/` is written. The console names the failed checks and rows, also saved in
`logs/last_failed_validation.md`.

| Problem | What to do |
|---|---|
| No internet | A normal run is offline. Only the first setup (installing packages), `--download` and `--sample` need the network. |
| Port 9341 busy | The dashboard uses the next free port and prints the address. |
| Wrong or old Python | Install Python 3.12 or newer and run again; a broken `.venv` is rebuilt automatically. |
| A raw file was edited | `git checkout -- data/raw` |
| A setting was edited | `git checkout -- config.yaml` |

**Repository map**

```
README.md          this file (generated from src/readme_template.md)
requirements.txt   pinned dependencies
config.yaml        paths, sources, retries, thresholds, twist
run.sh, run.bat    one command for the pipeline (Mac/Linux, Windows)
schedule.md        scheduled job and retry plan
data/raw/          untouched dated snapshots, cached pages and MANIFEST.csv
data/interim/      per-source cleaned files
data/rejected/     rejected rows, each with a reject_reason
data/final/        final datasets and data_dictionary.csv
reports/           source evaluation, quality, cleaning, integration, validation, figures
src/               one module per stage, pipeline.py and trace.py
tests/             unit tests
notebooks/         exploration only (the pipeline does not depend on them)
logs/              pipeline.log and download.log (UTC timestamps)
app/, serve.sh     optional dashboard
```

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
8. **Explicit UTC dates:** Games years become the real opening date (table in `src/dates.py`; merges still use the nominal year); annual indicators
   become 31 December UTC; invalid dates are logged.
9. **Raw is sacred, output is gated:** every run re-hashes all 35 raw files against
   `data/raw/MANIFEST.csv` and runs 19 checks (19 passed on this run,
   see [`reports/validation_report.md`](reports/validation_report.md)). Outputs are built in a scratch folder and
   moved into place only if the whole run succeeds, so a failure publishes nothing.

## 6. Figures

All six figures are produced by the pipeline with pandas plotting and saved to `reports/figures/`.
Each has a one-to-two sentence finding in [`reports/visualization_notes.md`](reports/visualization_notes.md).

- **Missing values per column, before and after cleaning** (`reports/figures/fig1_missing_before_after.png`) - Exact-name matching left 16% of rows without a country code; after cleaning only 3% remain (teams with no current country).
- **Medals against GDP, 2024 (log scale)** (`reports/figures/fig2_medals_vs_gdp.png`) - Across 87 medal-winning countries in 2024, GDP and medals have a rank correlation of 0.65, so richer countries tend to win more but the spread is wide. The GDP axis is logarithmic because values span several orders of magnitude.
- **Top 15 countries by medals per million people, 2024 (3+ medals)** (`reports/figures/fig3_top15_per_million.png`) - New Zealand leads 2024 with 3.78 medals per million people, ahead of Bahrain (2.52). Only countries with at least 3 medals and a comparable team history are ranked.
- **Egypt medals at every Summer Games** (`reports/figures/fig4_egypt_medals.png`) - Egypt won 41 medals in 12 of 30 Games, with a best of 6 in 2020; zero bars are Games without a medal, including those not attended. The 1960 medals were won as the United Arab Republic.
- **Main numeric column before and after cleaning** (`reports/figures/fig5_total_before_after.png`) - Raw rows include the tournament summary rows (maximum 1,080 medals); after cleaning the median stays 5 but the largest real team total is 248, so the summary row is the only extreme outlier removed.
- **Rows matched in the main merge versus one source only** (`reports/figures/fig6_main_merge.png`) - 1,060 medal rows matched a population/GDP row; 371 medal rows had no indicator (mostly pre-1960 Games). In Games years, 2,625 indicator rows had no medal.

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
