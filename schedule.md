# Schedule and retry plan

## Normal run

The pipeline is offline-first: it reads the dated raw snapshots in `data/raw/` and the cached
pages in `data/raw/cache/`. A normal run never contacts the live sites.

```bash
./run.sh                 # full pipeline from saved raw data
./run.sh --stage figures # re-run just one late stage
```

## Refresh schedule (semester)

Raw is sacred: a refresh never edits an existing snapshot. The fetch code creates a new dated
snapshot only when a source is missing; every page is downloaded once.

```cron
# every Monday at 03:15, refresh anything that is missing, rebuild, keep the log
15 3 * * 1  cd /home/ahmed/Downloads/DW_Project && ./run.sh --download >> logs/cron.log 2>&1
```

On Windows Task Scheduler: weekly trigger, action `bash -lc "./run.sh --download"`, start in the
project folder.

## Retry plan

| Failure | Behaviour |
|---|---|
| HTTP 429 / 500 / 502 / 503 / 504 | `requests` retries 3 times with exponential backoff (1.5x), 30 s timeout each |
| Network down | The run aborts with a logged error; the previous raw snapshots stay untouched, so the offline pipeline still works |
| One Wikipedia page missing | That Games is skipped with a warning and appears in `reports/data_quality_report.md` via the row counts |
| A source is permanently dead | Switch to an equivalent source, document it in `reports/source_evaluation.md` (this is what happened to REST Countries v3.1) |
| Validation failure | `reports/validation_report.md` lists the failing check and row count; the pipeline exits non-zero so cron reports it |
