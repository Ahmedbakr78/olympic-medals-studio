"""Live download of a small sample from each source (./run.sh --sample 10).

Writes only to data/sample/ (git-ignored). The raw snapshots and MANIFEST.csv are never touched.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from .clean_wikipedia import _main_table
from .common import ROOT, PoliteClient, write_json
from .fetch_wikipedia import _robots_allows
from .staging import staging_dir

SAMPLE_DIR = ROOT / "data" / "sample"


def _trim_table(html: str, n: int) -> str:
    """Header row plus the first n rows of the medal table."""
    found = _main_table(BeautifulSoup(html, "lxml"))
    if not found:
        raise ValueError("no medal table found in the sampled page")
    rows = found[0].find_all("tr")[: n + 1]
    return "<table>\n" + "\n".join(str(row) for row in rows) + "\n</table>\n"


def run_sample(cfg: dict[str, Any], logger: logging.Logger, n: int) -> None:
    """All three downloads succeed, or data/sample/ is left as it was."""
    with staging_dir() as staging:
        _download(cfg, logger, n, staging / SAMPLE_DIR.relative_to(ROOT))


def _download(cfg: dict[str, Any], logger: logging.Logger, n: int, out_dir: Path) -> None:
    client = PoliteClient(cfg, logger)
    sources = cfg["sources"]
    out_dir.mkdir(parents=True, exist_ok=True)
    logger.info("sample download: %s records per source into data/sample/ (User-Agent: %s)",
                n, cfg["http"]["user_agent"])

    # World Bank country API: ask the server for n records
    url = f"{sources['worldbank']['country_api_url']}?format=json&per_page={n}&page=1"
    records = client.get(url).json()[1]
    write_json(out_dir / "worldbank_countries.json", records)
    logger.info("sample worldbank: %s records", len(records))

    # one Wikipedia page, after checking robots.txt
    robots = client.get(sources["wikipedia"]["robots_url"]).text
    year = max(sources["wikipedia"]["pages"])
    url = f"{sources['wikipedia']['base_url']}/{sources['wikipedia']['pages'][year]}"
    if not _robots_allows(robots, urlparse(url).path):
        raise PermissionError(f"robots.txt disallows {url}")
    page = client.get(url).text
    (out_dir / f"wikipedia_{year}.html").write_text(_trim_table(page, n), encoding="utf-8", newline="\n")
    logger.info("sample wikipedia: header + %s table rows of %s", n, year)

    # country metadata is one static file: download, then keep n records and the configured fields
    fields = sources["countries"]["fields"].split(",")
    payload = client.get(sources["countries"]["url"]).json()
    sample = [{key: record.get(key) for key in fields} for record in payload[:n]]
    write_json(out_dir / "countries.json", sample)
    logger.info("sample countries: %s of %s records", len(sample), len(payload))
