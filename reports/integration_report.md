# Integration report

Every merge records key cardinality and match counts before/after.

| merge | keys | left_rows | right_rows | rows_before | rows_after | right_key_unique | matched_keys | left_only_keys | right_only_keys | matched_rows | unmatched_left_rows |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| medals_to_mapping | team_name | 1431 | 166 | 1431 | 1431 | True | 166 | 0 | 0 | 1431 | 0 |
| medals_to_countries | mapped_cca3 | 1431 | 250 | 1431 | 1431 | True | 141 | 0 | 109 | 1390 | 41 |
| medals_to_indicators | mapped_cca3 + games_year | 1431 | 14292 | 1431 | 1431 | True | 1056 | 330 | 13236 | 1060 | 371 |
| countries_to_wb_metadata | cca3 | 250 | 217 | 250 | 250 | True | 216 | 34 | 1 | 216 | 34 |

Key reads:
- **medals_to_mapping:** every one of the 1,431 medal rows matched exactly one mapping row (right key unique = True).
- **medals_to_countries:** 1,390 rows matched a country code; the rest are teams with no current country (kept).
- **medals_to_indicators (main merge):** 1,060 rows matched a country-year indicator. Unmatched rows are pre-1960 Games (World Bank starts 1960) or unmapped teams. Many indicator rows have no medal (most countries never win).
- **countries_to_wb_metadata:** 216 countries matched the World Bank metadata for income level.

## Teams with no current country (kept in the dataset)

| team_name | mapping_type | n_rows | note |
| --- | --- | --- | --- |
| Australasia | defunct | 2 | Combined Australia/New Zealand team 1908-1912; two successors, left unmapped. |
| British West Indies | defunct | 1 | Combined Caribbean team (1960); many successors, left unmapped. |
| Czechoslovakia | defunct | 16 | Two successors (CZE, SVK); left unmapped by policy. |
| Independent Olympic Athletes | multinational | 1 | Athletes competing without a national team. |
| Independent Olympic Participants | multinational | 1 | Athletes competing without a national team (1992, 2012). |
| Individual Neutral Athletes | multinational | 1 | Neutral athletes without a national team (2024). |
| Mixed team | multinational | 3 | Teams of athletes from several countries (1896-1904). |
| Netherlands Antilles | defunct | 1 | Dissolved in 2010 into Curaçao, Sint Maarten and Bonaire; left unmapped. |
| Refugee Olympic Team | multinational | 1 | Athletes of many nationalities under the Olympic flag. |
| Yugoslavia | defunct | 14 | SFR Yugoslavia has seven successors; left unmapped by policy. |

## Medal rows whose team has no country match

| team_name | medal_rows |
| --- | --- |
| Australasia | 2 |
| British West Indies | 1 |
| Czechoslovakia | 16 |
| Independent Olympic Athletes | 1 |
| Independent Olympic Participants | 1 |
| Individual Neutral Athletes | 1 |
| Mixed team | 3 |
| Netherlands Antilles | 1 |
| Refugee Olympic Team | 1 |
| Yugoslavia | 14 |

## Same current country twice in one Games

The uniqueness check is on the **original team identity**. After mapping, a Games can have two rows for
one current country (for example East and West Germany). The efficiency table aggregates them by country
and Games, and flags rows that include a historical successor team.

| games_year | mapped_cca3 | mapped_country | team_rows | teams | medals |
| --- | --- | --- | --- | --- | --- |
| 1968 | DEU | Germany | 2 | East Germany, West Germany | 51 |
| 1972 | DEU | Germany | 2 | East Germany, West Germany | 106 |
| 1976 | DEU | Germany | 2 | East Germany, West Germany | 129 |
| 1988 | DEU | Germany | 2 | East Germany, West Germany | 142 |

## Country codes in the dimension with no medals

109 countries: Aruba, Angola, Anguilla, Åland Islands, Andorra, American Samoa, Antarctica, French Southern and Antarctic Lands, Antigua and Barbuda, Benin, Caribbean Netherlands, Bangladesh, Bosnia and Herzegovina, Saint Barthélemy, Belize, Bolivia, Brunei, Bhutan, Bouvet Island, Central African Republic...
