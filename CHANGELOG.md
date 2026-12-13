# Changelog

All notable changes to this project. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.2.0] - 2026-12-13

### Changed
- Project license changed from MIT to **AGPL-3.0** (GNU Affero General Public License v3.0).
- Removed decorative emoji from the README and project-site headings for a cleaner, text-first presentation.

## [1.1.0] - 2026-12-13

Dashboard and repository polish release.

### Added
- Collapsible desktop sidebar (icon rail) with a persisted setting, a top-bar toggle and the `[` shortcut; the mobile drawer stays full width.
- Searchable, grouped, flag-aware modern dropdowns on every select (countries, years, datasets, settings), with full keyboard navigation and viewport-aware positioning.
- Year-range builder on the Indicators view: the "To" list follows "From", impossible ranges are clamped, and a live range chip shows the span.
- Fuzzy-review columns in the team-mapping deliverable (`fuzzy_candidate`, `fuzzy_score`, `fuzzy_decision`) plus a documented above-threshold rejection.
- Traceability tool: `python -m src.trace --random 3`.
- GitHub Actions CI, GitHub Pages project site, long-form README with Mermaid diagrams and a v1.0.0 release.

### Changed
- Validation is now a hard gate: the pipeline exits non-zero and stops publication if a check fails.
- Missing-value policy and fuzzy review are explicit sections of the data quality report.
- README is generated from a template with diagrams, badges and a table of contents.

### Removed
- Redundant top-bar Settings button (the avatar and profile chip still open the drawer) and the duplicate Features links.

## [1.0.0] - 2026-12-13

First complete release of the Olympic Medals Studio.

### Data pipeline
- Scraped all 30 Summer Games medal-table pages from Wikipedia (1896-2024) with robots.txt checks, a descriptive User-Agent, a 1 second delay and on-disk page cache.
- Two table-layout parsers (`rank_nation`, `rank_noc`) returning identical columns, with rowspan expansion for tied ranks and host/footnote marker extraction.
- Country metadata ingestion (REST Countries equivalent, documented dead-source switch) with Arabic names.
- World Bank population and GDP bulk CSV ingestion plus a paginated country API; regional aggregates rejected with a reason.
- Reviewed historical team mapping: 166 team names, 156 mapped, 10 deliberately unmapped, fuzzy candidates logged for every name.
- Tidy reshaping of wide World Bank years into country-year rows and UTC reference dates.
- Four cardinality-checked merges with match counts before/after.
- Efficiency analysis (medals per million people / per billion GDP) and the Egypt case study.

### Quality
- 19 automated validation checks with a hard publication gate.
- SHA-256 manifest for 35 raw files, re-hashed every run.
- Rejected-row audit trail (medals, country metadata, World Bank).
- 26 unit tests for dates, Arabic normalisation, team names, robots rules, both table layouts and integer parsing.
- Fresh-copy rebuild verified byte-for-byte identical final datasets.

### Publishing
- Six pandas figures with computed findings.
- Source evaluation, data quality report, cleaning changelog, integration report, validation report and visualization notes.
- Data dictionary and five final datasets.
- Local dashboard: 14 views, light/dark/system themes, six accents, mobile drawer sidebar, command palette, 28 persisted settings and CSV export.

### Repository
- Long-form README with Mermaid architecture, ER and merge diagrams.
- GitHub Pages project website in `docs/`.
- MIT license, citation file and contribution guide.

[1.0.0]: https://github.com/Ahmedbakr78/olympic-medals-studio/releases/tag/v1.0.0
[1.1.0]: https://github.com/Ahmedbakr78/olympic-medals-studio/releases/tag/v1.1.0
[1.2.0]: https://github.com/Ahmedbakr78/olympic-medals-studio/releases/tag/v1.2.0

