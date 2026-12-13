# Schedule and retry plan

## Normal run

The pipeline is offline-first: it reads the dated raw snapshots in `data/raw/` and the cached
pages in `data/raw/cache/`. A normal run never contacts the live sites.

```bash
./run.sh                 # full pipeline from saved raw data
./run.sh --stage figures # re-run just one late stage
```

## Scheduled job (semester)

The scheduled job fetches **only missing sources** and then rebuilds everything. It does not refresh
snapshots that already exist, so with a complete `data/raw/` it downloads nothing and simply re-runs
the pipeline and its checks. Raw is sacred: an existing snapshot is never edited, and taking a newer
copy of a source is a deliberate manual change that is not part of this job.

```cron
# every Monday at 03:15: fetch anything missing, rebuild, keep the log
15 3 * * 1  cd /path/to/project && ./run.sh --download >> logs/cron.log 2>&1
```

On Windows Task Scheduler: weekly trigger, program `python`, arguments `-m src.pipeline --download`,
"Start in" the project folder (use the `python.exe` inside `.venv\Scripts`).

## Retry plan

| Failure | Behaviour |
|---|---|
| HTTP 429 / 500 / 502 / 503 / 504 | `requests` retries 3 times with exponential backoff (1.5x), 30 s timeout each |
| Network down | The run aborts with a logged error; the previous raw snapshots stay untouched, so the offline pipeline still works |
| One Wikipedia page missing | That Games is skipped with a warning and appears in `reports/data_quality_report.md` via the row counts |
| A source is permanently dead | Switch to an equivalent source, document it in `reports/source_evaluation.md` (this is what happened to REST Countries v3.1) |
| Validation failure | `reports/validation_report.md` lists the failing check and row count; the pipeline exits non-zero so cron reports it |
