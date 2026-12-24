# Served check

Server command used: `.venv/bin/python -m uvicorn app:app --host 0.0.0.0 --port 8000`

First lines printed:

```
INFO:     Started server process [14786]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

Help text check: fetched `http://127.0.0.1:8000/app`. The page contained this exact line:

```
wider range is a fit to two real series and can still miss. It has a widest limit.
```

Browser console: the browser blocked `localhost`, so I could not open the page in the browser. The console log list was empty.

Cap line check with `wide_range` on: called `/api/field/analyze` with `forecast_day` 10 and `wide_range` true. The API returned `wide_range_capped: True`. The browser was blocked, so I could not see the page. The page's JavaScript shows this exact line when that flag is true:

```
This range is at its widest allowed, because the forecast day is far from your last measurement. Treat it as a rough guide.
```

Cap line check with `wide_range` off: called `/api/epa/analyze` for Fig2a with 2 hidden points and `wide_range` false. `wide_range_capped` was absent. The rows were day 24 (1.924, 1.758-2.092) and day 27 (3.202, 2.781-3.644). Both matched the golden file.

Server stopped after this check.

Second machine: Linux, Python 3.11, numpy 2.4.6, scipy 1.17.1, not pinned; full suite 648 passed, 2 xfailed.

## Output guards

The two guards pin these numbers:

- `tests/golden_limit_units.json`: the 7-row, 50 ug/L field result, its quantiles, p_exceed, plan, detection limits, methods note, and report HTML.
- `tests/golden_run_speed.json`: the 7-, 40-, and 5000-row field results, chart data, methods notes, report HTML, wait checks, and quantiles.

A small numeric change passes within a 1e-9 relative tolerance. A wording change fails because the non-numeric text is compared exactly.

To re-record after a deliberate library update, run `scripts/record_golden.py` with the new library versions installed, then review the diff in the golden files before committing.