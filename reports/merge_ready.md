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

Merged tree test result: 650 passed, 2 xfailed, 1 warning (tip 6896873, pushed 2026-12-24T14:28:45Z).

## Update 2026-12-24
- Tip commit: 6896873 (merge of main 569f56f into branch).
- Main moved: yes (added MIT License); merged cleanly, no conflicts.
- Suite: 650 passed, 2 xfailed, 1 warning.
- GitHub: mergeable true, state unstable; Vercel preview check success; 139 commits.
