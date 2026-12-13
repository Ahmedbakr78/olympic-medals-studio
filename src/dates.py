"""Stage 4 - explicit date parsing, UTC conversion and invalid-date logging."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone

# Opening date of each Summer Games (opening ceremony; 1900 had none, so the first day of competition).
# The key is the nominal Games year used in every merge. The 2020 Games were held in 2021, and the
# 1956 equestrian events were held in Stockholm in June, months before the Melbourne opening.
GAMES_OPENING_DATES = {
    1896: "1896-04-06", 1900: "1900-05-14", 1904: "1904-07-01", 1908: "1908-07-13", 1912: "1912-07-06",
    1920: "1920-08-14", 1924: "1924-07-05", 1928: "1928-07-28", 1932: "1932-07-30", 1936: "1936-08-01",
    1948: "1948-07-29", 1952: "1952-07-19", 1956: "1956-11-22", 1960: "1960-08-25", 1964: "1964-10-10",
    1968: "1968-10-12", 1972: "1972-08-26", 1976: "1976-07-17", 1980: "1980-07-19", 1984: "1984-07-28",
    1988: "1988-09-17", 1992: "1992-07-25", 1996: "1996-07-19", 2000: "2000-09-15", 2004: "2004-08-13",
    2008: "2008-08-08", 2012: "2012-07-27", 2016: "2016-08-05", 2020: "2021-07-23", 2024: "2024-07-26",
}


def games_date_utc(year: int | str, logger: logging.Logger | None = None) -> str | None:
    """Opening date of the Games of that nominal year, as a UTC timestamp; log invalid input."""
    try:
        opening = GAMES_OPENING_DATES[int(year)]
    except (TypeError, ValueError, OverflowError, KeyError):
        if logger:
            logger.warning("invalid Games year, date dropped: %r", year)
        return None
    return f"{opening}T00:00:00Z"


def indicator_date_utc(year: int | str, logger: logging.Logger | None = None) -> str | None:
    """World Bank values are annual: use 31 December of that year, in UTC."""
    try:
        dt = datetime(int(year), 12, 31, tzinfo=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError, OverflowError):
        if logger:
            logger.warning("invalid World Bank year, date dropped: %r", year)
        return None


def parse_iso_date_utc(raw: str, logger: logging.Logger | None = None) -> str | None:
    """Parse an explicit YYYY-MM-DD date and return it as UTC midnight."""
    try:
        dt = datetime.strptime(raw.strip(), "%Y-%m-%d").replace(tzinfo=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except (AttributeError, ValueError):
        if logger:
            logger.warning("invalid ISO date: %r", raw)
        return None


LAST_EDIT_RE = re.compile(
    r"last edited on\s+(\d{1,2}\s+\w+\s+\d{4}),\s*at\s+(\d{2}:\d{2})", re.IGNORECASE)


def wikipedia_last_edited(html: str, logger: logging.Logger | None = None) -> str | None:
    """Extract the page revision timestamp from the HTML footer and convert to UTC."""
    match = LAST_EDIT_RE.search(html)
    if not match:
        if logger:
            logger.warning("no 'last edited' date found in Wikipedia page")
        return None
    raw = f"{match.group(1)} {match.group(2)}"
    try:
        dt = datetime.strptime(raw, "%d %B %Y %H:%M").replace(tzinfo=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        if logger:
            logger.warning("invalid Wikipedia revision date: %r", raw)
        return None
