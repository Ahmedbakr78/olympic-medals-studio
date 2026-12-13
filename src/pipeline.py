"""One-command pipeline: fetch -> clean -> map -> transform -> integrate -> analyse
-> validate (raw hashes) -> figures -> publish."""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from .analyze import analyze
from .clean_countries import clean_countries
from .clean_wikipedia import clean_wikipedia, wikipedia_page_dates
from .clean_worldbank import clean_wb_country_metadata, clean_worldbank
from .common import ROOT, PoliteClient, blank_to_na, ensure_dirs, load_config, read_table, setup_logging
from .fetch_countries import fetch_countries
from .fetch_wikipedia import fetch_wikipedia
from .fetch_worldbank import fetch_worldbank
from .figures import make_figures
from .integrate import integrate
from .provenance import raw_latest, verify_manifest
from .sample import run_sample
from .publish import (publish_app_data, publish_datasets, publish_readme, publish_reports,
                      write_validation_report)
from .team_mapping import build_team_mapping
from .transform import transform_indicators, transform_medals
from .validation import run_validation

LATE_STAGES = {"validate", "figures", "publish"}
STAGES = ["fetch", "clean", "mapping", "transform", "integrate", "analyze", "validate", "figures", "publish"]


def _save(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8")


def _raw_ready(cfg: dict[str, Any]) -> bool:
    checks = [
        raw_latest(cfg, "wikipedia", "2024", "html"),
        raw_latest(cfg, "countries", "countries", "json"),
        raw_latest(cfg, "worldbank", "population", "zip"),
        raw_latest(cfg, "worldbank", "gdp", "zip"),
        raw_latest(cfg, "worldbank", "country_metadata", "json"),
    ]
    return all(c is not None for c in checks)


def _fetch(cfg: dict[str, Any], logger: logging.Logger, download: bool) -> None:
    if not download and not _raw_ready(cfg):
        raise SystemExit("Raw snapshots are missing. Run ./run.sh --download once, then the pipeline works offline.")
    http = cfg["http"]
    logger.info("HTTP client: timeout=%ss retries=%s backoff=%sx min_delay=%ss",
                http["timeout_seconds"], http["retries"], http["backoff_factor"], http["min_delay_seconds"])
    logger.info("User-Agent: %s", http["user_agent"])
    client = PoliteClient(cfg, logger)
    fetch_wikipedia(cfg, client, logger)
    fetch_countries(cfg, client, logger)
    fetch_worldbank(cfg, client, logger)


def _finalise_validation(validation: pd.DataFrame, cfg: dict[str, Any], logger: logging.Logger) -> None:
    """Save the checks, write the report and stop the run if anything failed."""
    _save(validation, ROOT / cfg["paths"]["interim"] / "validation.csv")
    write_validation_report(validation, cfg)
    failed = validation[~validation["passed"]]
    if len(failed):
        logger.error("validation failed: %s check(s): %s", len(failed), ", ".join(failed["check"]))
        raise SystemExit(1)
    logger.info("validation gate passed (%s checks)", len(validation))


def run_full(cfg: dict[str, Any], logger: logging.Logger, download: bool, stop_after: str | None = None) -> None:
    interim = ROOT / cfg["paths"]["interim"]
    rejected = ROOT / cfg["paths"]["rejected"]
    final = ROOT / cfg["paths"]["final"]

    _fetch(cfg, logger, download)
    if stop_after == "fetch":
        return

    medals_kept, medals_rej = clean_wikipedia(cfg, logger)
    countries, countries_rej = clean_countries(cfg, logger)
    wb_kept, wb_rej, wb_meta = clean_worldbank(cfg, logger)
    wb_countries = clean_wb_country_metadata(cfg, logger)
    medals_kept, medals_rej, countries, countries_rej, wb_countries = map(
        blank_to_na, (medals_kept, medals_rej, countries, countries_rej, wb_countries))
    _save(medals_kept, interim / "medals_kept.csv")
    _save(medals_rej, rejected / "medals_rejected.csv")
    _save(countries, interim / "countries_cleaned.csv")
    _save(countries_rej, rejected / "countries_rejected.csv")
    _save(wb_kept, interim / "worldbank_long.csv")
    _save(wb_rej, rejected / "worldbank_rejected.csv")
    page_dates = wikipedia_page_dates(cfg, logger)
    _save(page_dates, interim / "wikipedia_page_dates.csv")
    if stop_after == "clean":
        return

    mapping = blank_to_na(build_team_mapping(medals_kept, countries, cfg, logger))
    _save(mapping, interim / "team_mapping.csv")
    if stop_after == "mapping":
        return

    medals_t = transform_medals(medals_kept, logger)
    indicators = transform_indicators(wb_kept, logger)
    _save(medals_t, interim / "medals_transformed.csv")
    _save(indicators, interim / "indicators_wide.csv")
    if stop_after == "transform":
        return

    integrated, merge_stats = integrate(medals_t, mapping, countries, indicators, wb_countries, logger)
    _save(integrated["medals"], interim / "medals_integrated.csv")
    _save(integrated["countries"], interim / "countries_enriched.csv")
    (interim / "merge_stats.json").write_text(json.dumps(merge_stats, indent=2), encoding="utf-8")
    if stop_after == "integrate":
        return

    results = analyze(integrated["medals"], cfg, logger)
    _save(results["efficiency_ranking"], interim / "efficiency_ranking.csv")
    _save(results["egypt_by_games"], interim / "egypt_by_games.csv")
    if stop_after == "analyze":
        return

    manifest_check = verify_manifest(cfg)
    validation = run_validation({
        "cfg": cfg, "medals": integrated["medals"], "medals_raw": pd.concat([medals_kept, medals_rej]),
        "medals_kept": medals_kept, "medals_rejected": medals_rej,
        "mapping": mapping, "countries": countries, "countries_rejected": countries_rej,
        "indicators": indicators, "wb_kept": wb_kept, "wb_rejected": wb_rej,
        "merge_stats": merge_stats, "manifest_check": manifest_check,
    }, logger)
    _finalise_validation(validation, cfg, logger)
    if stop_after == "validate":
        return

    ctx = {
        "medals": integrated["medals"], "medals_raw": pd.concat([medals_kept, medals_rej]),
        "medals_kept": medals_kept, "medals_rejected": medals_rej, "mapping": mapping,
        "countries": integrated["countries"], "countries_rejected": countries_rej,
        "indicators": indicators, "wb_kept": wb_kept, "wb_rejected": wb_rej,
        "merge_stats": merge_stats, "efficiency_ranking": results["efficiency_ranking"],
        "egypt_by_games": results["egypt_by_games"], "cfg": cfg,
    }
    figures = make_figures(ctx, cfg, logger)
    if stop_after == "figures":
        return

    datasets = publish_datasets(ctx, cfg, logger)
    publish_app_data(ctx, datasets, figures, validation, cfg, logger)
    publish_reports(ctx, datasets, validation, figures, cfg, logger)
    publish_readme(ctx, datasets, validation, figures, cfg, logger)
    logger.info("pipeline finished: %s final medal rows, %s/%s checks passed",
                len(datasets["olympic_medals.csv"]), int(validation["passed"].sum()), len(validation))


def load_late_ctx(cfg: dict[str, Any], logger: logging.Logger) -> dict[str, Any]:
    interim = ROOT / cfg["paths"]["interim"]
    rejected = ROOT / cfg["paths"]["rejected"]
    final = ROOT / cfg["paths"]["final"]
    medals = read_table(final / "olympic_medals.csv").rename(columns={"total_medals": "total_calc"})
    medals_raw = pd.concat([read_table(interim / "medals_kept.csv"), read_table(rejected / "medals_rejected.csv")])
    egypt = json.loads((ROOT / cfg["paths"]["app_data"] / "egypt.json").read_text(encoding="utf-8"))
    return {
        "medals": medals, "medals_raw": medals_raw,
        "medals_kept": read_table(interim / "medals_kept.csv"),
        "medals_rejected": read_table(rejected / "medals_rejected.csv"),
        "mapping": read_table(final / "team_mapping.csv"),
        "countries": read_table(final / "countries.csv"),
        "countries_rejected": read_table(rejected / "countries_rejected.csv"),
        "indicators": read_table(final / "indicators_country_year.csv"),
        "wb_kept": read_table(interim / "worldbank_long.csv"),
        "wb_rejected": read_table(rejected / "worldbank_rejected.csv"),
        "merge_stats": json.loads((interim / "merge_stats.json").read_text(encoding="utf-8")),
        "efficiency_ranking": read_table(final / "efficiency_ranking.csv"),
        "egypt_by_games": pd.DataFrame(egypt["by_games"]),
        "cfg": cfg,
    }


def run_late(cfg: dict[str, Any], logger: logging.Logger, stage: str) -> None:
    ctx = load_late_ctx(cfg, logger)
    app_dir = ROOT / cfg["paths"]["app_data"]
    if stage == "validate":
        manifest_check = verify_manifest(cfg)
        validation = run_validation({**ctx, "manifest_check": manifest_check}, logger)
        _finalise_validation(validation, cfg, logger)
    elif stage == "figures":
        make_figures(ctx, cfg, logger)
    else:
        validation = pd.read_csv(ROOT / cfg["paths"]["interim"] / "validation.csv", keep_default_na=False)
        fig_path = app_dir / "figures.json"
        figures = json.loads(fig_path.read_text(encoding="utf-8")) if fig_path.exists() else make_figures(ctx, cfg, logger)
        datasets = publish_datasets(ctx, cfg, logger)
        publish_app_data(ctx, datasets, figures, validation, cfg, logger)
        publish_reports(ctx, datasets, validation, figures, cfg, logger)
        publish_readme(ctx, datasets, validation, figures, cfg, logger)
    logger.info("late stage finished: %s", stage)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Olympic medals data-wrangling pipeline")
    parser.add_argument("--download", action="store_true", help="fetch missing raw snapshots from the live sources")
    parser.add_argument("--stage", choices=["all"] + STAGES, default="all",
                        help="run everything, or (re)run one stage")
    parser.add_argument("--sample", type=int, nargs="?", const=10, metavar="N",
                        help="only download N records per source (default 10) into data/sample/ and exit")
    args = parser.parse_args(argv)
    cfg = load_config()
    ensure_dirs(cfg)
    logger = setup_logging(cfg, "pipeline")
    logger.info("pipeline start (stage=%s, download=%s)", args.stage, args.download)
    try:
        if args.sample is not None:
            run_sample(cfg, logger, args.sample)
        elif args.stage in LATE_STAGES and (ROOT / cfg["paths"]["final"] / "olympic_medals.csv").exists():
            run_late(cfg, logger, args.stage)
        else:
            run_full(cfg, logger, args.download, None if args.stage == "all" else args.stage)
    except Exception:
        logger.exception("pipeline failed")
        raise


if __name__ == "__main__":
    main()
