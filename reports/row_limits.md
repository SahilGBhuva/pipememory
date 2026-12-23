# Per-sample detection limits

- A Field file may carry its own detection limit in a column named `detection limit`, `detection_limit`, `dl`, `reporting limit` or `reporting_limit` (capital letters ignored). Each row then uses its own limit.
- A blank or 0 row limit uses the single field limit and shows `Row n: no detection limit. Using the field limit.` in Data problems.
- A file without that column uses the single field limit, as before.
- The forecast, bands, waits, exceedance and display line use row limits. The Limits panel says `This file has its own detection limits.` with the range (for example `1 to 10 µg/L`).
- Answers stay the same when every row carries the same limit as the field value.
- Example file: `examples/mixed_limits.csv` (mixed limits, plus one blank and one 0 row).
- Screenshots: `screenshots/row_limits_390.png`, `screenshots/row_limits_1280.png`.
- Full suite: 572 passed, 2 xfailed, 1 warning.