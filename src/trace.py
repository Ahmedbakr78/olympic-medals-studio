"""Trace a final medal row back to its raw record and every change-log step.

Usage:
    python -m src.trace --games 2024 --team "United States"
    python -m src.trace --random 3
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import random
import sys
from pathlib import Path

import pandas as pd

from .common import ROOT, load_config, read_table


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _applies(step: str, column: str, row: pd.Series) -> bool:
    col = str(column).lower()
    if "row_kind" in col:
        return False  # final rows are data rows, summary rows were rejected
    if "team_raw" in col:
        return True
    if "rank_official" in col:
        return True
    if col == "cca3":
        return row.get("mapped_cca3") == "XKX"
    if "mapped_cca3" in col and "team_name" in col:
        return str(row.get("mapping_type")) in {"successor", "renamed"}
    if "mapped_cca3" in col:
        return pd.isna(row.get("mapped_cca3"))
    if "games_date_utc" in col or "indicator_date_utc" in col:
        return True
    if "country_code" in col or col == "value":
        return pd.notna(row.get("population_year"))
    return False


def trace(row: pd.Series, mapping: pd.DataFrame, indicators: pd.DataFrame,
          manifest: pd.DataFrame, changelog: pd.DataFrame) -> str:
    out = []
    out.append("=" * 78)
    out.append(f"FINAL ROW  {row['games_label']}  ·  {row['team_raw']}  ·  total {row['total_medals']}")
    out.append("=" * 78)
    out.append(f"final file : data/final/olympic_medals.csv")
    out.append(f"games      : {row['games_year']}   date (UTC): {row['games_date_utc']}")
    out.append(f"team       : {row['team_raw']!r} -> {row['team_name']!r}   host marker: {row['host_marker']}")
    out.append(f"medals     : G {row['gold']}  S {row['silver']}  B {row['bronze']}  = {row['total_medals']} "
               f"(reported {row['total_reported']}, discrepancy {row['total_discrepancy']})")

    raw_path = ROOT / "data" / "raw" / "wikipedia" / str(row["source_file"])
    manifest_row = manifest[manifest["file"].astype(str).str.endswith(str(row["source_file"]))]
    hash_ok = bool(manifest_row["sha256"].iloc[0] == _sha256(raw_path)) if len(manifest_row) else False
    html = raw_path.read_text(encoding="utf-8", errors="replace")
    name_seen = str(row["team_name"]) in html
    year_seen = str(int(row["games_year"])) in html
    out.append("")
    out.append(f"raw record : {raw_path.relative_to(ROOT)}")
    out.append(f"provenance : sha256 matches MANIFEST.csv = {hash_ok}   ({_sha256(raw_path)[:20]}…)")
    out.append(f"in raw HTML: team name found = {name_seen}   Games year found = {year_seen}")

    map_row = mapping[mapping["team_name"] == row["team_name"]]
    out.append("")
    if len(map_row):
        m = map_row.iloc[0]
        out.append(f"mapping    : {m['team_name']} -> {m['mapped_cca3'] or 'UNMAPPED'} "
                   f"({m['mapping_type']}, {m['mapping_method']}, confidence {m['confidence']}, reviewed {m['reviewed']})")
        out.append(f"reason     : {m['note'] if isinstance(m['note'], str) and m['note'] else '(exact match, no note)'}")
    else:
        out.append("mapping    : (no mapping row)")

    if pd.notna(row.get("mapped_cca3")):
        ind = indicators[(indicators["cca3"] == row["mapped_cca3"]) & (indicators["year"] == row["games_year"])]
        if len(ind):
            i = ind.iloc[0]
            out.append(f"indicators : population {i['population']:,.0f} · GDP ${i['gdp']:,.0f} "
                       f"({i['indicator_date_utc']})")
        else:
            out.append("indicators : no population/GDP row for this country-year (kept as missing)")
    else:
        out.append("indicators : team has no current country, no indicator join")

    out.append("")
    out.append("change log steps that touched this row:")
    for _, step in changelog.iterrows():
        if _applies(step["step"], step["column"], row):
            out.append(f"  [x] {step['step']:<18} {step['column']:<32} {step['rule'][:70]}")
    return "\n".join(out)


def _count(text: str) -> int:
    if not text.isdigit() or int(text) < 1:
        raise argparse.ArgumentTypeError(f"expected a whole number of 1 or more, got {text!r}")
    return int(text)


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):  # Arabic and symbols on a Windows console or pipe
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Trace final rows back to raw data")
    parser.add_argument("--games", type=int)
    parser.add_argument("--team")
    parser.add_argument("--random", type=_count, default=0)
    parser.add_argument("--seed", type=int, help="seed for --random (default: a new seed each time, printed)")
    args = parser.parse_args(argv)
    cfg = load_config()
    try:
        medals = read_table(ROOT / cfg["paths"]["final"] / "olympic_medals.csv")
        mapping = read_table(ROOT / cfg["paths"]["final"] / "team_mapping.csv")
        indicators = read_table(ROOT / cfg["paths"]["final"] / "indicators_country_year.csv")
        manifest = pd.read_csv(ROOT / cfg["paths"]["raw"] / "MANIFEST.csv")
        changelog = pd.read_csv(ROOT / cfg["paths"]["reports"] / "cleaning_changelog.csv")
    except FileNotFoundError as error:
        raise SystemExit(f"ERROR: {error.filename} is missing. Run ./run.sh (Windows: run.bat) first.")

    selected = medals.copy()
    if args.games:
        selected = selected[selected["games_year"] == args.games]
    if args.team:
        selected = selected[selected["team_name"].str.contains(args.team, case=False, na=False, regex=False)]
    if args.random:
        seed = args.seed if args.seed is not None else random.randrange(10**6)
        rng = random.Random(seed)
        selected = medals.iloc[rng.sample(range(len(medals)), min(args.random, len(medals)))]
        print(f"(random seed {seed}, {len(selected)} rows; repeat with --seed {seed})")
    elif args.games or args.team:
        selected = selected.head(5)
    else:
        selected = selected.head(1)

    if not len(selected):
        wanted = " ".join(str(part) for part in (args.games, args.team) if part)
        message = f"ERROR: no medal row matches {wanted!r}."
        close = difflib.get_close_matches(args.team or "", sorted(medals["team_name"].unique()), n=3)
        if close:
            message += f" Did you mean: {', '.join(close)}?"
        if args.games and args.games not in set(medals["games_year"]):
            message += f" There were no Summer Games in {args.games} in this dataset."
        raise SystemExit(message)

    for _, row in selected.iterrows():
        print(trace(row, mapping, indicators, manifest, changelog))


if __name__ == "__main__":
    main()
