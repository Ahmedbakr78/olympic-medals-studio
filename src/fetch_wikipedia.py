"""Stage 1a - ethical Wikipedia scraping with robots.txt check and cached pages."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .common import PoliteClient
from .provenance import raw_latest, save_raw, set_raw_rows

SOURCE = "wikipedia"


def _robots_allows(robots_text: str, path: str) -> bool:
    """Small robots.txt check for the '*' agent (good enough for en.wikipedia.org)."""
    applies = False
    disallow: list[str] = []
    for line in robots_text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        field, value = (part.strip() for part in line.split(":", 1))
        field = field.lower()
        if field == "user-agent":
            applies = value == "*"
        elif field == "disallow" and applies and value:
            disallow.append(value)
    return not any(path.startswith(rule) for rule in disallow)


def fetch_wikipedia(cfg: dict[str, Any], client: PoliteClient, logger: logging.Logger) -> dict[int, Path]:
    base = cfg["sources"]["wikipedia"]["base_url"]
    pages: dict[int, str] = cfg["sources"]["wikipedia"]["pages"]
    out: dict[int, Path] = {}

    # 1) robots.txt is fetched once, saved as evidence, and checked before scraping.
    robots_path = raw_latest(cfg, SOURCE, "robots", "txt")
    if robots_path is None:
        resp = client.get(cfg["sources"]["wikipedia"]["robots_url"], cache_name="wikipedia_robots.txt")
        robots_path = save_raw(cfg, SOURCE, "robots", resp.content, "txt",
                               cfg["sources"]["wikipedia"]["robots_url"], notes="robots.txt evidence")
    robots_text = robots_path.read_text(encoding="utf-8", errors="replace")
    set_raw_rows(cfg, robots_path, len(robots_text.splitlines()), notes="robots.txt evidence")
    sample_path = urlparse(f"{base}/{pages[2024]}").path
    if not _robots_allows(robots_text, sample_path):
        raise PermissionError(f"robots.txt disallows {sample_path}")
    logger.info("robots.txt allows %s", sample_path)

    # 2) One cached download per Games page, at least 1s apart.
    for year, slug in sorted(pages.items()):
        path = raw_latest(cfg, SOURCE, str(year), "html")
        if path is None:
            url = f"{base}/{slug}"
            resp = client.get(url, cache_name=f"wikipedia_{year}.html")
            path = save_raw(cfg, SOURCE, str(year), resp.content, "html", url,
                            notes=f"medal table page {year}")
        out[int(year)] = path
        logger.info("wikipedia %s -> %s", year, path.name)
    return out
