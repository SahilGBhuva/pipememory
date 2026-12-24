# Backup and restore

Added `SAVE A BACKUP` and `RESTORE FROM A BACKUP` next to `EXPORT ALL CASES`.

`SAVE A BACKUP` downloads `pipememory-backup-<date>.json` with every saved case, its runs, its saved range check, notes, and Limits and Display settings.

`RESTORE FROM A BACKUP` reads that file and asks: `This backup has N cases. Add them to your M cases, or replace your M cases?` with `Add`, `Replace`, and `Cancel`. `Add` never overwrites; a name clash becomes `Name (2)`. `Replace` asks `This deletes your M cases on this computer. Are you sure?` first. A newer-version file stops with `This backup is from a newer version of PipeMemory. Update PipeMemory first.` A non-backup file stops with `This is not a PipeMemory backup file.` After restore: `Added N cases.` or `Replaced M cases with N cases.`

A one-case backup is about 4.1 KB; a three-case backup is about 11.7 KB. A wrong file changes nothing. Screenshots: screenshots/backup-390.png, screenshots/backup-1280.png.

Tests: 605 passed, 2 xfailed, 1 warning. Commit e3ba8ad.