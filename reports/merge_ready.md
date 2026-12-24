# Merge readiness

Commit count between `main` (569f56f) and this branch: 141.

Merge dry run: clean, no conflicts.

Deleted files:
- `web/js/case_backup.js`
- `web/js/cases_backup.js`

No other dead files found in `web/js/` or `web/css/` (every module is referenced). Report files are project records, not runtime assets; none were deleted.

Files left alone and why:
- `web/js/backup.js`: the single backup module kept.
- All other `web/js/` and `web/css/` files: referenced by `web/app.html` or by another module.
- All files in `reports/`: kept as project history.

Merged tree test result: 613 passed, 2 xfailed, 1 warning.