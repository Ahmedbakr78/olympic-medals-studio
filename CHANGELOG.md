# Changelog

All notable changes to this project. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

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
