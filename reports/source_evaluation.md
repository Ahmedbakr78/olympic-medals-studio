# Source evaluation

Project: **Olympic Games Medals & Country Indicators** - personal twist parameter: case-study country
**Egypt (EGY)**, recent Games
**2024**.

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

Raw snapshots: **35 files** ({'countries': 1, 'wikipedia': 31, 'worldbank': 3}), each with a SHA-256 hash in `data/raw/MANIFEST.csv`.
