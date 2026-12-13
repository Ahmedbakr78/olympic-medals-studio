# Validation report

**19 / 19 checks passed.**


| check | description | passed | failing_rows | detail |
| --- | --- | --- | --- | --- |
| total_equals_gold_silver_bronze | total = gold + silver + bronze for every medal row | True | 0 | max \|difference\| = 0 |
| no_negative_medal_counts | no medal count is negative | True | 0 |  |
| unique_games_team | each Games appears once per team | True | 0 |  |
| all_summer_games_present | at least 25 Summer Games present | True | 0 | 30 Games: 1896-2024 |
| games_years_in_window | Games years within 1896-2024 | True | 0 |  |
| games_dates_valid_utc | every Games date parses as UTC | True | 0 | explicit format %Y-%m-%dT%H:%M:%SZ |
| mapping_unique_per_team | one mapping row per historical team name | True | 0 |  |
| mapping_reviewed | every mapping decision is reviewed | True | 0 |  |
| mapped_codes_exist | every mapped country code exists in the country dimension | True | 0 | 156 mapped teams, 10 unmapped |
| country_codes_unique | ISO3 code is unique in the country dimension | True | 0 |  |
| indicators_unique_country_year | one indicator row per country-year | True | 0 |  |
| indicators_positive | population and GDP are positive when present | True | 0 |  |
| manifest_hashes_match | raw files match MANIFEST.csv hashes | True | 0 | 35 raw files re-hashed |
| medal_rows_reconcile | Wikipedia raw rows = kept + rejected | True | 0 | raw <tr> rows=1461, pages without table=0, kept=1431, rejected=30 |
| indicator_rows_reconcile | World Bank raw rows = kept + rejected | True | 0 | raw=35112, kept=28644, rejected=6468 |
| country_rows_reconcile | country raw rows = kept + rejected | True | 0 | raw=250, kept=250, rejected=0 |
| host_markers_removed | no host/footnote markers left in team names | True | 0 | 30 host rows flagged |
| required_fields_present | required medal fields are never null | True | 0 |  |
| merge_right_keys_unique | every merge's right key is unique (cardinality checked) | True | 0 | 4 merges checked |
