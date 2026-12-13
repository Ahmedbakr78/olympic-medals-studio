"""Shared helpers: config, logging, hashing, polite HTTP with retries and cache."""
from __future__ import annotations

import hashlib
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import requests
import yaml
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]


def load_config(path: str | Path = ROOT / "config.yaml") -> dict[str, Any]:
    """Read config.yaml; a typo in it ends with a readable message instead of a traceback."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            cfg = yaml.safe_load(fh)
        threshold = cfg["cleaning"]["fuzzy_match_threshold"]
        if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0 <= threshold <= 100:
            raise ValueError(f"cleaning.fuzzy_match_threshold must be a number from 0 to 100, got {threshold!r}")
        recent = cfg["project"]["twist"]["recent_games_year"]
        games = sorted(cfg["sources"]["wikipedia"]["pages"])
        if recent not in games:
            raise ValueError(f"project.twist.recent_games_year must be a Summer Games year "
                             f"({', '.join(str(y) for y in games[-5:])}, ...), got {recent!r}")
    except (OSError, UnicodeError, yaml.YAMLError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(f"ERROR: cannot use {path}: {type(error).__name__}: {error}\n"
                         "Fix the setting (or restore the file with: git checkout -- config.yaml) and run again.")
    return cfg


# Identifier columns that must stay text: "004" is not 4, and Namibia's "NA" is not missing.
CODE_COLUMNS = ("cca2", "cca3", "ccn3", "cioc", "mapped_cca3", "iso2", "country_code")


def read_table(path: str | Path) -> pd.DataFrame:
    """Read a pipeline CSV: code columns as strings, only the empty field is missing."""
    return pd.read_csv(path, dtype={col: str for col in CODE_COLUMNS}, keep_default_na=False, na_values=[""])


def blank_to_na(df: pd.DataFrame) -> pd.DataFrame:
    """Treat empty strings as missing, so a full run profiles data like a CSV reload does."""
    return df.replace("", float("nan"))


def ensure_dirs(cfg: dict[str, Any]) -> None:
    for key in ("raw", "interim", "rejected", "final", "reports", "figures", "logs", "app_data", "cache"):
        (ROOT / cfg["paths"][key]).mkdir(parents=True, exist_ok=True)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_stamp() -> str:
    return utc_now().strftime("%Y-%m-%dT%H:%M:%SZ")


def date_tag() -> str:
    return utc_now().strftime("%Y%m%d")


class _UtcFormatter(logging.Formatter):
    converter = time.gmtime  # timestamps in UTC, never local time

    def formatTime(self, record, datefmt=None):  # noqa: N802 - stdlib signature
        dt = datetime.fromtimestamp(record.created, timezone.utc)
        return dt.strftime(datefmt or "%Y-%m-%dT%H:%M:%SZ")


def setup_logging(cfg: dict[str, Any], name: str = "pipeline") -> logging.Logger:
    log_path = ROOT / cfg["paths"]["logs"] / f"{name}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = _UtcFormatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    sh.addFilter(lambda record: not getattr(record, "file_only", False))  # tracebacks stay in the log
    logger.addHandler(fh)
    logger.addHandler(sh)
    logger.propagate = False
    return logger


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: str | Path, payload: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2, default=str)


def read_json(path: str | Path) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


class PoliteClient:
    """HTTP client with timeouts, retries, a minimum delay and an on-disk cache.

    Each URL is downloaded once; later runs read the cache, never the live site.
    """

    def __init__(self, cfg: dict[str, Any], logger: logging.Logger):
        self.cfg = cfg
        self.logger = logger
        self.http = cfg["http"]
        self.cache_dir = ROOT / cfg["paths"]["cache"]
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        retry = Retry(
            total=self.http["retries"],
            backoff_factor=self.http["backoff_factor"],
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET", "HEAD"),
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)
        self.session.headers.update({"User-Agent": self.http["user_agent"]})
        self._last_request = 0.0

    def _wait(self) -> None:
        elapsed = time.monotonic() - self._last_request
        remaining = self.http["min_delay_seconds"] - elapsed
        if remaining > 0:
            self.logger.info("waiting %.2f s before the next request (min_delay_seconds)", remaining)
            time.sleep(remaining)
        self._last_request = time.monotonic()

    def get(self, url: str, *, cache_name: str | None = None, timeout: int | None = None,
            allow_redirects: bool = True) -> requests.Response:
        cache_path = None
        if cache_name:
            cache_path = self.cache_dir / cache_name
            if cache_path.exists():
                self.logger.info("cache hit: %s", cache_path.name)
                return _CachedResponse(cache_path.read_bytes(), url)
        self._wait()
        self.logger.info("GET %s", url)
        resp = self.session.get(url, timeout=timeout or self.http["timeout_seconds"],
                                allow_redirects=allow_redirects)
        resp.raise_for_status()
        if cache_path is not None:
            cache_path.write_bytes(resp.content)
        return resp


class _CachedResponse:
    """Minimal response object for cached bytes."""

    def __init__(self, content: bytes, url: str):
        self.content = content
        self.url = url
        self.status_code = 200
        self.text = content.decode("utf-8", errors="replace")
        self.encoding = "utf-8"

    def json(self) -> Any:
        return json.loads(self.text)
