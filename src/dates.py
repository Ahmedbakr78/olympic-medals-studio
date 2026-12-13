"""Stage 4 - explicit date parsing, UTC conversion and invalid-date logging."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone

# The Games run mid-year; 1 July is only a reference instant inside the Games
# year. Population and GDP are annual values, so the join uses the year.
GAMES_REFERENCE_MONTH_DAY = (7, 1)


def games_date_utc(year: int | str, logger: logging.Logger | None = None) -> str | None:
    """Convert a Games year to an explicit UTC timestamp; log invalid input."""
    try:
        year_int = int(year)
        dt = datetime(year_int, *GAMES_REFERENCE_MONTH_DAY, tzinfo=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError, OverflowError):
        if logger:
            logger.warning("invalid Games year, date dropped: %r", year)
        return None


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
