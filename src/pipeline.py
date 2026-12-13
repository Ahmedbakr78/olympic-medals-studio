"""One-command pipeline: fetch -> clean -> map -> transform -> integrate -> analyse
-> validate (raw hashes) -> figures -> publish."""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd
import requests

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
from .staging import staged_outputs
from .publish import (md_table, publish_app_data, publish_datasets, publish_readme, publish_reports,
                      write_validation_report)
from .team_mapping import build_team_mapping
from .transform import transform_indicators, transform_medals
from .validation import run_validation

LATE_STAGES = {"validate", "figures", "publish"}
STAGES = ["fetch", "clean", "mapping", "transform", "integrate", "analyze", "validate", "figures", "publish"]


def _save(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8", lineterminator="\n")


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


FAILURE_REPORT = "last_failed_validation.md"  # in logs/, git-ignored


def _stop(failed: pd.DataFrame, rows: dict[str, pd.DataFrame], cfg: dict[str, Any], logger: logging.Logger) -> None:
    """Report failed checks on the console, in the log and in logs/last_failed_validation.md, then exit 1.

    The caller's staged outputs are thrown away, so no published file changes.
    """
    logger.error("RUN STOPPED - validation failed: %s check(s): %s", len(failed), ", ".join(failed["check"]))
    body = ["# Last failed validation", ""]
    for _, check in failed.iterrows():
        name = check["check"]
        logger.error("  FAILED %s: %s (%s rows) %s", name, check["description"], check["failing_rows"], check["detail"])
        body += [f"## {name}", "", f"{check['description']} - {check['failing_rows']} failing. {check['detail']}", ""]
        table = rows.get(name)
        if table is not None and len(table):
            for line in table.head(15).to_string(index=False).splitlines():
                logger.error("    %s", line)
            if len(table) > 15:
                logger.error("    ... %s more in logs/%s", len(table) - 15, FAILURE_REPORT)
            body += [md_table(table, max_rows=200), ""]
    path = ROOT / cfg["paths"]["logs"] / FAILURE_REPORT
    path.write_text("\n".join(body), encoding="utf-8")
    logger.error("No output was changed (data, reports, figures, app data and README are as before).")
    logger.error("Details: logs/%s", FAILURE_REPORT)
    raise SystemExit(1)


def _check_raw(cfg: dict[str, Any], logger: logging.Logger, download: bool) -> None:
    """Re-hash the raw files before anything is parsed, so a damaged file cannot crash a later step."""
    if not (ROOT / cfg["paths"]["raw"] / "MANIFEST.csv").exists():
        if download:
            return
        raise SystemExit("data/raw/MANIFEST.csv is missing. Restore it with: git checkout -- data/raw")
    manifest = verify_manifest(cfg)
    changed = manifest["exists"] & ~manifest["hash_ok"]
    missing = ~manifest["exists"] & (not download)
    bad = manifest[changed | missing]
    if not len(bad):
        return
    table = pd.DataFrame({"file": bad["file"], "problem": ["changed since download" if e else "missing"
                                                          for e in bad["exists"]]})
    failed = pd.DataFrame([{"check": "manifest_hashes_match", "description": "raw files match MANIFEST.csv hashes",
                            "failing_rows": len(bad), "detail": "restore with: git checkout -- data/raw"}])
    _stop(failed, {"manifest_hashes_match": table}, cfg, logger)


def _finalise_validation(validation: pd.DataFrame, cfg: dict[str, Any], out: dict[str, Any],
                         logger: logging.Logger) -> None:
    """Stop the run if any check failed; otherwise save the checks and the report."""
    failed = validation[~validation["passed"]]
    if len(failed):
        _stop(failed, validation.attrs.get("failing_rows", {}), cfg, logger)
    _save(validation, ROOT / out["paths"]["interim"] / "validation.csv")
    write_validation_report(validation, out)
    (ROOT / cfg["paths"]["logs"] / FAILURE_REPORT).unlink(missing_ok=True)
    logger.info("validation gate passed (%s checks)", len(validation))


def run_full(cfg: dict[str, Any], out: dict[str, Any], logger: logging.Logger, download: bool) -> None:
    interim = ROOT / out["paths"]["interim"]
    rejected = ROOT / out["paths"]["rejected"]

    _check_raw(cfg, logger, download)
    _fetch(out, logger, download)

    medals_kept, medals_rej = clean_wikipedia(cfg, logger)
    countries, countries_rej = clean_countries(cfg, logger)
    wb_kept, wb_rej, wb_meta = clean_worldbank(out, logger)
    wb_countries = clean_wb_country_metadata(cfg, logger)
    medals_kept, medals_rej, countries, countries_rej, wb_countries = map(
        blank_to_na, (medals_kept, medals_rej, countries, countries_rej, wb_countries))
    code = cfg["project"]["twist"]["case_study_country"]
    if code not in set(countries["cca3"]):
        raise SystemExit(f"ERROR: project.twist.case_study_country {code!r} is not an ISO3 country code "
                         "(for example EGY or USA). No output was changed.")
    _save(medals_kept, interim / "medals_kept.csv")
    _save(medals_rej, rejected / "medals_rejected.csv")
    _save(countries, interim / "countries_cleaned.csv")
    _save(countries_rej, rejected / "countries_rejected.csv")
    _save(wb_kept, interim / "worldbank_long.csv")
    _save(wb_rej, rejected / "worldbank_rejected.csv")
    page_dates = wikipedia_page_dates(cfg, logger)
    _save(page_dates, interim / "wikipedia_page_dates.csv")

    mapping = blank_to_na(build_team_mapping(medals_kept, countries, cfg, logger))
    _save(mapping, interim / "team_mapping.csv")

    medals_t = transform_medals(medals_kept, logger)
    indicators = transform_indicators(wb_kept, logger)
    _save(medals_t, interim / "medals_transformed.csv")
    _save(indicators, interim / "indicators_wide.csv")

    integrated, merge_stats = integrate(medals_t, mapping, countries, indicators, wb_countries, logger)
    _save(integrated["medals"], interim / "medals_integrated.csv")
    _save(integrated["countries"], interim / "countries_enriched.csv")
    (interim / "merge_stats.json").write_text(json.dumps(merge_stats, indent=2), encoding="utf-8", newline="\n")

    results = analyze(integrated["medals"], cfg, logger)
    _save(results["efficiency_ranking"], interim / "efficiency_ranking.csv")
    _save(results["egypt_by_games"], interim / "egypt_by_games.csv")

    manifest_check = verify_manifest(cfg)
    validation = run_validation({
        "cfg": cfg, "medals": integrated["medals"], "medals_raw": pd.concat([medals_kept, medals_rej]),
        "medals_kept": medals_kept, "medals_rejected": medals_rej,
        "mapping": mapping, "countries": countries, "countries_rejected": countries_rej,
        "indicators": indicators, "wb_kept": wb_kept, "wb_rejected": wb_rej,
        "merge_stats": merge_stats, "manifest_check": manifest_check,
    }, logger)
    _finalise_validation(validation, cfg, out, logger)

    ctx = {
        "medals": integrated["medals"], "medals_raw": pd.concat([medals_kept, medals_rej]),
        "medals_kept": medals_kept, "medals_rejected": medals_rej, "mapping": mapping,
        "countries": integrated["countries"], "countries_rejected": countries_rej,
        "indicators": indicators, "wb_kept": wb_kept, "wb_rejected": wb_rej,
        "merge_stats": merge_stats, "efficiency_ranking": results["efficiency_ranking"],
        "egypt_by_games": results["egypt_by_games"], "cfg": cfg,
    }
    figures = make_figures(ctx, out, logger)

    datasets = publish_datasets(ctx, out, logger)
    publish_app_data(ctx, datasets, figures, validation, out, logger)
    publish_reports(ctx, datasets, validation, figures, out, logger)
    publish_readme(ctx, datasets, validation, figures, out, logger)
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


def run_late(cfg: dict[str, Any], out: dict[str, Any], logger: logging.Logger, stage: str) -> None:
    """Re-run one late stage from the saved tables, then refresh every output that depends on it."""
    _check_raw(cfg, logger, False)
    ctx = load_late_ctx(cfg, logger)
    app_dir = ROOT / cfg["paths"]["app_data"]
    if stage == "validate":
        validation = run_validation({**ctx, "manifest_check": verify_manifest(cfg)}, logger)
        _finalise_validation(validation, cfg, out, logger)
    else:
        validation = pd.read_csv(ROOT / cfg["paths"]["interim"] / "validation.csv", keep_default_na=False)
    fig_path = app_dir / "figures.json"
    if stage == "figures" or not fig_path.exists():
        figures = make_figures(ctx, out, logger)
    else:
        figures = json.loads(fig_path.read_text(encoding="utf-8"))
    datasets = publish_datasets(ctx, out, logger)
    publish_app_data(ctx, datasets, figures, validation, out, logger)
    publish_reports(ctx, datasets, validation, figures, out, logger)
    publish_readme(ctx, datasets, validation, figures, out, logger)
    logger.info("late stage finished: %s", stage)


def _positive(text: str) -> int:
    value = int(text) if text.lstrip("-").isdigit() else 0
    if value < 1:
        raise argparse.ArgumentTypeError(f"expected a whole number of 1 or more, got {text!r}")
    return value


NETWORK_HINT = ("Check the internet connection (or the HTTPS_PROXY / HTTP_PROXY settings). "
                "A normal run without --download or --sample needs no network.")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Olympic medals data-wrangling pipeline")
    parser.add_argument("--download", action="store_true", help="fetch missing raw snapshots from the live sources")
    parser.add_argument("--stage", choices=["all"] + STAGES, default="all",
                        help="validate/figures/publish reuse the saved tables; any earlier stage "
                             "recomputes from raw. Every stage carries through to the final outputs")
    parser.add_argument("--sample", type=_positive, nargs="?", const=10, metavar="N",
                        help="only download N records per source (default 10) into data/sample/ and exit")
    args = parser.parse_args(argv)
    cfg = load_config()
    ensure_dirs(cfg)
    logger = setup_logging(cfg, "pipeline")
    logger.info("pipeline start (stage=%s, download=%s)", args.stage, args.download)
    try:
        if args.sample is not None:
            run_sample(cfg, logger, args.sample)
            return
        with staged_outputs(cfg) as out:
            if args.stage in LATE_STAGES and (ROOT / cfg["paths"]["final"] / "olympic_medals.csv").exists():
                run_late(cfg, out, logger, args.stage)
            else:
                run_full(cfg, out, logger, args.download)
    except KeyboardInterrupt:
        logger.error("Stopped by Ctrl-C. No output was changed.")
        raise SystemExit(130)
    except Exception as error:
        logger.error("pipeline failed", exc_info=True, extra={"file_only": True})
        if isinstance(error, requests.RequestException):
            logger.error("RUN STOPPED - a download failed (%s). %s", type(error).__name__, NETWORK_HINT)
        else:
            logger.error("RUN STOPPED - %s: %s", type(error).__name__, error)
            logger.error("The full traceback is at the end of logs/pipeline.log.")
        logger.error("No output was changed.")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
