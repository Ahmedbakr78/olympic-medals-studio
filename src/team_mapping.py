"""Stage 2d - reviewed historical team-name mapping (keeps the original name).

Rules applied in order:
  1. the curated alias table below (reviewed by a human),
  2. exact match against a country's common/official name or IOC code,
  3. fuzzy match against country names (threshold from config.yaml) - flagged
     `reviewed = False` until someone reviews it,
  4. otherwise the team stays unmapped and is listed with its reason.

`mapped_cca3` never replaces the original name: both `team_name` and
`team_raw` remain in every output table.
"""
from __future__ import annotations

import difflib
import logging
import re
import unicodedata
from typing import Any

import pandas as pd

# team name -> (cca3 or None, mapping_type, note)
# mapping_type: current | renamed | successor | multinational | defunct
ALIASES: dict[str, tuple[str | None, str, str]] = {
    "Australasia": (None, "defunct", "Combined Australia/New Zealand team 1908-1912; two successors, left unmapped."),
    "Bohemia": ("CZE", "successor", "Bohemia was part of today's Czech Republic."),
    "British West Indies": (None, "defunct", "Combined Caribbean team (1960); many successors, left unmapped."),
    "Cape Verde": ("CPV", "renamed", "Country renamed Cabo Verde; same ISO code."),
    "Ceylon": ("LKA", "renamed", "Renamed Sri Lanka in 1972."),
    "Chinese Taipei": ("TWN", "renamed", "IOC name for Taiwan."),
    "Czechoslovakia": (None, "defunct", "Two successors (CZE, SVK); left unmapped by policy."),
    "East Germany": ("DEU", "successor", "German Democratic Republic; reunited with Germany in 1990."),
    "Formosa": ("TWN", "renamed", "Historical name of Taiwan."),
    "FR Yugoslavia": ("SRB", "successor", "FR Yugoslavia -> Serbia and Montenegro -> Serbia."),
    "Great Britain": ("GBR", "renamed", "IOC team; the country name in the API is United Kingdom."),
    "Independent Olympic Athletes": (None, "multinational", "Athletes competing without a national team."),
    "Independent Olympic Participants": (None, "multinational", "Athletes competing without a national team (1992, 2012)."),
    "Individual Neutral Athletes": (None, "multinational", "Neutral athletes without a national team (2024)."),
    "Kosovo": ("XKX", "current", "Kosovo is not in every ISO list; REST Countries uses XKX."),
    "Macedonia": ("MKD", "renamed", "Now North Macedonia; same ISO code."),
    "Mixed team": (None, "multinational", "Teams of athletes from several countries (1896-1904)."),
    "Netherlands Antilles": (None, "defunct", "Dissolved in 2010 into Curaçao, Sint Maarten and Bonaire; left unmapped."),
    "North Korea": ("PRK", "renamed", "Official name: Democratic People's Republic of Korea."),
    "ROC": ("RUS", "successor", "Russian Olympic Committee (2020-2022); mapped to Russia with a note."),
    "Refugee Olympic Team": (None, "multinational", "Athletes of many nationalities under the Olympic flag."),
    "Russian Empire": ("RUS", "successor", "Pre-1917 Russian team."),
    "Serbia and Montenegro": ("SRB", "successor", "State union dissolved 2006; Serbia continued the Olympic committee seat."),
    "South Korea": ("KOR", "renamed", "Official name: Republic of Korea."),
    "Soviet Union": ("RUS", "successor", "USSR; Russia is the Olympic continuity, other ex-USSR states are also successors."),
    "Türkiye": ("TUR", "renamed", "Country renamed from Turkey; same ISO code."),
    "Turkey": ("TUR", "renamed", "Renamed Türkiye; same ISO code."),
    "Unified Team": ("RUS", "successor", "1992 combined ex-USSR team; mapped to Russia for continuity, documented."),
    "United Arab Republic": ("EGY", "successor", "Egypt-Syria union (1958-1961); Egypt is the continuing state."),
    "United Team of Germany": ("DEU", "successor", "Combined FRG/GDR team 1956-1964 (code EUA)."),
    "Virgin Islands": ("VIR", "renamed", "IOC name of the US Virgin Islands (ISV), not the British Virgin Islands."),
    "West Germany": ("DEU", "successor", "Federal Republic of Germany; reunited in 1990."),
    "Yugoslavia": (None, "defunct", "SFR Yugoslavia has seven successors; left unmapped by policy."),
}


def normalize_name(value: str) -> str:
    """Casefold, strip accents/punctuation and collapse spaces for matching."""
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.replace("&", " and ")
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip().casefold()


def _country_lookup(countries: pd.DataFrame, logger: logging.Logger) -> dict[str, str]:
    """Normalised name/IOC code -> ISO3. A key that hits two codes is logged and not matched."""
    hits: dict[str, set[str]] = {}
    for _, row in countries.iterrows():
        for value in (row.get("name_common"), row.get("name_official"), row.get("cioc")):
            if isinstance(value, str) and value.strip():
                hits.setdefault(normalize_name(value), set()).add(row["cca3"])
    for key, codes in sorted(hits.items()):
        if len(codes) > 1:
            logger.warning("ambiguous country name %r -> %s; not used for exact matching", key, sorted(codes))
    return {key: next(iter(codes)) for key, codes in hits.items() if len(codes) == 1}


def build_team_mapping(medals: pd.DataFrame, countries: pd.DataFrame,
                       cfg: dict[str, Any], logger: logging.Logger) -> pd.DataFrame:
    lookup = _country_lookup(countries, logger)
    common_names = list(dict.fromkeys(countries["name_common"].dropna()))
    threshold = cfg["cleaning"]["fuzzy_match_threshold"]

    stats = (medals.groupby("team_name")
             .agg(n_rows=("games_year", "size"),
                  games_years_seen=("games_year", lambda s: ", ".join(str(y) for y in sorted(set(s)))),
                  example_raw=("team_raw", "first"))
             .reset_index())

    records = []
    for _, row in stats.iterrows():
        team = row["team_name"]
        mapped, mtype, method, confidence, reviewed, note = None, "unmapped", "none", 0.0, True, ""
        best_name, best_score = max(
            ((c, difflib.SequenceMatcher(None, normalize_name(team), normalize_name(c)).ratio() * 100)
             for c in common_names), default=("", 0.0), key=lambda x: x[1])
        if team in ALIASES:
            mapped, mtype, note = ALIASES[team]
            method = "curated_alias" if mapped else "unmapped"
            confidence = 100.0
            reviewed = True
        elif normalize_name(team) in lookup:
            mapped = lookup[normalize_name(team)]
            mtype, method, confidence, reviewed = "current", "exact_name", 100.0, True
        elif best_score >= threshold:
            mapped = lookup.get(normalize_name(best_name))
            mtype, method, confidence, reviewed = "current", "fuzzy", round(best_score, 1), False
            note = f"fuzzy candidate: {best_name}"
        else:
            note = "no country match above threshold"
            method = "fuzzy_rejected"
            confidence = round(best_score, 1)

        if method == "fuzzy":
            fuzzy_decision = "accepted"
        elif mapped:
            fuzzy_decision = "not_needed"
        elif team in ALIASES:
            fuzzy_decision = "rejected_after_review" if best_score >= threshold else "reviewed_unmapped"
        elif best_score >= threshold:
            fuzzy_decision = "above_threshold_needs_review"
        else:
            fuzzy_decision = "rejected_below_threshold"

        country = ""
        if mapped:
            match = countries.loc[countries["cca3"] == mapped, "name_common"]
            country = match.iloc[0] if len(match) else ""
        records.append({
            "team_name": team,
            "team_raw_example": row["example_raw"],
            "n_rows": int(row["n_rows"]),
            "games_years_seen": row["games_years_seen"],
            "mapped_cca3": mapped,
            "mapped_country": country,
            "mapping_type": mtype,
            "mapping_method": method,
            "confidence": confidence,
            "reviewed": reviewed,
            "note": note,
            "fuzzy_candidate": best_name,
            "fuzzy_score": round(best_score, 1),
            "fuzzy_decision": fuzzy_decision,
        })

    mapping = pd.DataFrame(records).sort_values(["mapped_cca3", "team_name"], na_position="last").reset_index(drop=True)
    review_needed = mapping[~mapping["reviewed"]]
    logger.info("team mapping: %s teams, %s mapped, %s unmapped, %s need review",
                len(mapping), int(mapping["mapped_cca3"].notna().sum()),
                int(mapping["mapped_cca3"].isna().sum()), len(review_needed))
    if len(review_needed):
        logger.warning("unreviewed fuzzy matches: %s", ", ".join(review_needed["team_name"]))
    return mapping
