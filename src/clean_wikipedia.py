"""Stage 2a - parse Wikipedia medal tables with one function per layout.

Layouts observed across the 30 Summer Games pages:
  * rank_nation : Rank | Nation | Gold | Silver | Bronze | Total   (8 older Games, 1896-1968)
  * rank_noc    : Rank | NOC    | Gold | Silver | Bronze | Total   (the other 22 Games)

Both functions return the exact same columns. Host markers (*), medal-change
markers (double dagger), daggers and bracketed footnotes are stripped from the
team name but kept in `team_raw` so every row stays traceable.

The HTML table grid is expanded with pandas.read_html, which handles the
rowspan cells used for tied ranks; BeautifulSoup selects the table and the
layout, and every row (data, summary or malformed) is accounted for.
"""
from __future__ import annotations

import logging
import re
from io import StringIO
from typing import Any

import pandas as pd
from bs4 import BeautifulSoup
from bs4.element import Tag

from .common import ROOT, load_config
from .provenance import set_raw_rows

MEDAL_COLS = ["games_year", "rank_official", "team_raw", "team_name", "markers",
              "gold", "silver", "bronze", "total_reported", "layout", "source_file", "row_kind"]

MARKERS = "*‡†"
NOTE_RE = re.compile(r"\[[^\]]*\]")


def _cell_text(cell: Tag) -> str:
    return re.sub(r"\s+", " ", cell.get_text(" ", strip=True)).strip()


def _to_int(value: Any) -> int | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    digits = re.sub(r"[^\d]", "", str(value))
    return int(digits) if digits else None


def _main_table(soup: BeautifulSoup) -> tuple[Tag, str] | None:
    for table in soup.find_all("table"):
        headers = [_cell_text(c).lower() for c in table.find_all("th")[:10]]
        if "gold" in headers and "silver" in headers and "bronze" in headers and "total" in headers:
            team = next((h for h in headers if h.startswith(("nation", "noc", "team", "country"))), None)
            if team:
                return table, ("rank_nation" if team.startswith("nation") else "rank_noc")
    return None


def _expand(table: Tag) -> pd.DataFrame:
    """HTML grid -> DataFrame, with rowspan cells (tied ranks) repeated on every row."""
    try:
        frame = pd.read_html(StringIO(str(table)))[0]
    except ValueError:
        return pd.DataFrame()
    frame.columns = [str(c).strip() for c in frame.columns]
    return frame


def _rows(frame: pd.DataFrame, team_col: str, rank_col: str, year: int, source_file: str,
          layout: str) -> list[dict[str, Any]]:
    def col(*prefixes: str) -> str | None:
        for name in frame.columns:
            if name.lower().startswith(prefixes):
                return name
        return None

    gold_col, silver_col = col("gold"), col("silver")
    bronze_col, total_col = col("bronze"), col("total")
    if not all([gold_col, silver_col, bronze_col, total_col]):
        return []

    rows = []
    for _, r in frame.iterrows():
        team_raw = "" if pd.isna(r[team_col]) else str(r[team_col]).strip()
        rank_raw = "" if pd.isna(r[rank_col]) else str(r[rank_col]).strip()
        if not team_raw and not rank_raw:
            continue
        medals = {k: _to_int(r[c]) for k, c in
                  (("gold", gold_col), ("silver", silver_col), ("bronze", bronze_col), ("total", total_col))}
        is_summary = rank_raw.lower().startswith("total") or team_raw.lower().startswith("total")
        is_malformed = any(v is None for v in medals.values())
        row_kind = "summary" if is_summary else ("malformed" if is_malformed else "data")
        markers = "".join(ch for ch in MARKERS if ch in team_raw)
        team_name = NOTE_RE.sub("", team_raw)
        team_name = team_name.translate({ord(ch): None for ch in MARKERS}).strip()
        rows.append({
            "games_year": year,
            "rank_official": None if is_summary else _to_int(rank_raw),
            "team_raw": team_raw,
            "team_name": team_name,
            "markers": markers,
            "gold": medals["gold"],
            "silver": medals["silver"],
            "bronze": medals["bronze"],
            "total_reported": medals["total"],
            "layout": layout,
            "source_file": source_file,
            "row_kind": row_kind,
        })
    return rows


def parse_rank_nation_table(table: Tag, year: int, source_file: str) -> list[dict[str, Any]]:
    """Layout A: Rank | Nation | Gold | Silver | Bronze | Total (8 Games between 1896 and 1968)."""
    frame = _expand(table)
    if not {"Rank", "Nation"} <= set(frame.columns):
        return []
    return _rows(frame, team_col="Nation", rank_col="Rank", year=year, source_file=source_file,
                 layout="rank_nation")


def parse_rank_noc_table(table: Tag, year: int, source_file: str) -> list[dict[str, Any]]:
    """Layout B: Rank | NOC | Gold | Silver | Bronze | Total (the other 22 Games, including all since 1972)."""
    frame = _expand(table)
    if not {"Rank", "NOC"} <= set(frame.columns):
        return []
    return _rows(frame, team_col="NOC", rank_col="Rank", year=year, source_file=source_file,
                 layout="rank_noc")


PARSERS = {"rank_nation": parse_rank_nation_table, "rank_noc": parse_rank_noc_table}


def clean_wikipedia(cfg: dict[str, Any], logger: logging.Logger) -> tuple[pd.DataFrame, pd.DataFrame]:
    raw_dir = ROOT / cfg["paths"]["raw"] / "wikipedia"
    all_rows: list[dict[str, Any]] = []
    for path in sorted(raw_dir.glob("wikipedia_*_*.html"), key=lambda p: int(p.name.split("_")[1])):
        if not re.match(r"wikipedia_\d{4}_\d{8}\.html$", path.name):
            continue
        year = int(path.name.split("_")[1])
        soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "lxml")
        found = _main_table(soup)
        if not found:
            logger.warning("%s: no medal table found", path.name)
            continue
        table, layout = found
        rows = PARSERS[layout](table, year, path.name)
        all_rows.extend(rows)
        set_raw_rows(cfg, path, len(rows), notes=f"medal table rows parsed ({layout})")
        logger.info("%s: %s rows via %s", path.name, len(rows), layout)

    df = pd.DataFrame(all_rows, columns=MEDAL_COLS)
    if df.empty:
        return df, df

    n_raw = len(df)
    # Summary rows are not teams: reject them, never delete them silently.
    total_mask = df["row_kind"] == "summary"
    # malformed rows and rows whose medal cells could not be parsed
    bad_numeric = (df["row_kind"] == "malformed") | df[["gold", "silver", "bronze", "total_reported"]].isna().any(axis=1)
    # exact duplicate team rows inside the same Games page (data rows only)
    dup_mask = df[df["row_kind"] == "data"].duplicated(subset=["games_year", "team_name"], keep="first")
    dup_mask = dup_mask.reindex(df.index, fill_value=False)

    mask = total_mask | bad_numeric | dup_mask
    rejected = df[mask].copy()

    def reason(row: pd.Series) -> str:
        if row["row_kind"] == "summary":
            return "summary_total_row"
        if row["row_kind"] == "malformed":
            return "malformed_medal_row"
        if row[["gold", "silver", "bronze", "total_reported"]].isna().any():
            return "non_numeric_medal_count"
        return "duplicate_team_games"

    rejected["reject_reason"] = [reason(r) for _, r in rejected.iterrows()]
    final = df[~mask].copy()

    # An implausible medal count is a scraping artefact and is rejected.
    max_medals = cfg["cleaning"]["max_medals_per_team_games"]
    implausible = final["total_reported"] > max_medals
    if implausible.any():
        extra = final[implausible].copy()
        extra["reject_reason"] = "implausible_medal_count"
        rejected = pd.concat([rejected, extra], ignore_index=True)
        final = final[~implausible].copy()

    assert len(final) + len(rejected) == n_raw, "raw rows must reconcile with final + rejected"
    logger.info("wikipedia rows: raw=%s kept=%s rejected=%s", n_raw, len(final), len(rejected))

    final["host_marker"] = final["markers"].str.contains(r"\*", regex=True)
    final = final.drop(columns=["markers", "row_kind"])
    return final, rejected


def count_raw_table_rows(cfg: dict[str, Any]) -> tuple[int, int]:
    """Count medal-table <tr> data rows straight from the raw HTML, without using the parser.

    Returns (rows that contain at least one <td>, pages without a medal table).
    """
    total = missing = 0
    for path in sorted((ROOT / cfg["paths"]["raw"] / "wikipedia").glob("wikipedia_*_*.html")):
        if not re.match(r"wikipedia_\d{4}_\d{8}\.html$", path.name):
            continue
        soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "lxml")
        for table in soup.select("table.wikitable"):
            header = table.find("tr")
            if header and {"gold", "silver", "bronze"} <= {_cell_text(c).lower() for c in header.find_all("th")}:
                total += sum(1 for tr in table.find_all("tr") if tr.find("td"))
                break
        else:
            missing += 1
    return total, missing


def wikipedia_page_dates(cfg: dict[str, Any], logger: logging.Logger) -> pd.DataFrame:
    """Parse the 'last edited' date of every cached page (explicit format -> UTC)."""
    from .dates import wikipedia_last_edited
    rows = []
    for path in sorted((ROOT / cfg["paths"]["raw"] / "wikipedia").glob("wikipedia_*_*.html"),
                       key=lambda p: int(p.name.split("_")[1])):
        if not re.match(r"wikipedia_\d{4}_\d{8}\.html$", path.name):
            continue
        html = path.read_text(encoding="utf-8", errors="replace")
        rows.append({"file": path.name, "games_year": int(path.name.split("_")[1]),
                     "last_edited_utc": wikipedia_last_edited(html, logger)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    cfg = load_config()
    log = logging.getLogger("clean_wikipedia")
    logging.basicConfig(level=logging.INFO)
    kept, rej = clean_wikipedia(cfg, log)
    print(kept.head())
    print(rej["reject_reason"].value_counts())
