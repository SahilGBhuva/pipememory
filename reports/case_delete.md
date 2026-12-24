# Saved case delete

## What changed

- Saved cases had no single-case remove path before this change. Each saved case card now has a native, `type="button"` **DELETE** action next to **EDIT NOTE** in a wrapping `.import-case-actions` row.
- Pressing **DELETE** removes nothing at once. It shows a short inline group under that case with the exact question `Delete this case?` and two native buttons: **YES, DELETE** and **CANCEL** (`.case-delete-confirm`, always inside the same card). `CANCEL`, pressing Escape, moving focus out of the row (Tab away), or clicking anywhere else closes the prompt and leaves the case and its stored value alone. Only **YES, DELETE** removes the case.
- After a successful delete, the top of the saved list shows `Case deleted.` with an **UNDO** button (`.case-delete-undo-line`). **UNDO** puts the exact same record back at the same list position, with the same note, name, numbers, settings and saved case text. It stays for 10 seconds (`CASE_UNDO_MS = 10000`), until another delete replaces it, or until the dialog/ page reloads; after 10 seconds the line is removed and the case stays deleted.
- Delete removes only the selected saved case from local storage key `pm-saved-cases`. The export code, run-all code, last run, result chart, current result on screen, methods note, sample wait check, data check, print report and search text are untouched. Export still reads `importCases.saved()` and writes the remaining cases, so the next export simply has one fewer row (verified through `/api/cases/export` in the test).
- If local storage cannot be written, `writeSavedCases` returns false, the saved list and stored value stay exactly as they were, the prompt closes, the top of the list shows the single line `The case could not be deleted.` (`.case-delete-error`), focus returns to the list, one announcement fires and the existing error toast is shown.
- Keyboard and screen reader:
  - **DELETE**, **YES, DELETE**, **CANCEL** and **UNDO** are native buttons reachable by Tab; focus moves to the inline prompt when it opens, Tab moves through **YES, DELETE** → **CANCEL**, and **CANCEL** returns focus to that card's **DELETE**.
  - Focus returns to `#cases-saved-list` after delete, after undo and after a blocked-storage failure. `#cases-saved-list` now has `aria-label="Saved cases"` and `tabindex="-1"`.
  - One live-region announcement fires on ask (`Delete this case?`), on delete (`Case deleted.`), and on undo (`Case restored.`); the blocked path announces `The case could not be deleted.`. Cancel, Tab away and click elsewhere add no announcement.
  - **UNDO** is reachable from the list with Tab and works with Enter.
- Styling: `.import-case-actions` and the inline prompt/undo/error rows wrap inside the dialog at both widths; `.case-delete-confirm:focus` and `#cases-saved-list:focus` show a visible focus ring; high-contrast mode adds borders to `.case-delete-confirm` and `.case-delete-line`; error text uses `var(--coral)`.
- Newest Help **What is new** changelog entry describes the delete flow and keeps the generic required words; the prior Display entry still has its own line. The Display test's changelog assertion was updated to check the newest bullet's shared words and the Display bullet separately, the same pattern used for the report-file bullet.
- No new dependency and no outside request were added. Files changed: `web/js/cases_import.js`, `web/app.html`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_case_delete.py` (new), `tests/test_display_options.py` (changelog assertion), `reports/case_delete.md`, `screenshots/case_delete_1280.png`, `screenshots/case_delete_390.png`.

## Test result

- New `tests/test_case_delete.py` — 2 tests, both passing:
  1. Runs a Node stub of `web/js/cases_import.js` with three saved cases: checks **DELETE**/prompt labels and that ask removes nothing; `CANCEL` keeps the case and returns focus; Tab away and clicking elsewhere close the prompt and keep the case; closing and reopening the dialog with a prompt open clears the stale prompt and keeps the case; search text stays unchanged across delete and undo; one announcement each for ask, delete and undo; focus returns to the list; deleting only the selected case; **UNDO** restores the exact record at its original index with its note; another delete replaces the earlier undo; blocked storage leaves the list and stored value unchanged and shows `The case could not be deleted.`; and `/api/cases/export` returns 2 rows (one fewer than the 3-row baseline, deleted case absent, notes preserved) after delete, then 3 rows again with the exact original order and note after undo.
  2. Static checks: saved-list markup/accessibility attributes, local-only module (no imports, URLs, fetch/XHR/Image), existing app wiring for storage/announce/notify and export file-picker path unchanged, run-all still reads filtered saved entries, CSS wrap/focus/high-contrast rules, print report HTML unchanged and free of delete controls, and the changelog entry.
- Focused run of the touched and related files (`test_case_delete.py`, `test_case_search.py`, `test_import_cases.py`, `test_export_cases.py`, `test_display_options.py`, `test_limits.py`, `test_result_chart.py`, `test_report_file.py`): **21 passed, 1 warning in 12.45s**, exit 0.
- Full suite: `.venv/bin/python -m pytest -q` — **490 passed, 2 xfailed, 1 warning in 238.42s (0:03:58)**, exit 0.
- Doc-guard tests (`tests/test_offline.py -k 'lab_kit_and_readme_install_note or docs_have_no_hard_test_count_or_sha'`): **2 passed, 5 deselected, 1 warning in 1.13s**, exit 0.
- `node --check web/js/cases_import.js` passed; `git diff --check` clean.

## Browser check

Headless Chromium against the local app at `/app`, with three realistic saved cases seeded through `/api/custom/analyze` + `/api/case/save` and a finished built-in sample run (drawn result chart on canvas, result in `#glance`, methods note and sample wait check table present):

- **1280 px**: each card shows **EDIT NOTE** and **DELETE**; pressing **DELETE** shows `Delete this case?` with **YES, DELETE** and **CANCEL** inline under that case. Focus moves to the prompt; Tab reaches **YES, DELETE** then **CANCEL**; Enter on **CANCEL** leaves the case and returns focus to **DELETE**. Tab away from the row, Escape and clicking the dialog heading each close the prompt and keep all 3 cases and storage unchanged.
- **Keyboard delete, search and undo (1280 px)**: with search text `sample` entered, **DELETE** → Tab → Enter on **YES, DELETE** removes only `beta-line.json`; storage has `alpha-line.json,gamma-line.json`; search input still reads `sample`; the top line reads `Case deleted.` with **UNDO**; focus is on `#cases-saved-list`; live-region announcements are exactly `Delete this case?`, then `Case deleted.`. Tab from the list reaches **UNDO**; Enter restores `beta-line.json` at position 2 with note `second sample beta`, keeps search text `sample`, returns focus to the list, and adds exactly one `Case restored.` announcement. Result chart HTML, current result `#glance`, `#last-run-host` HTML, methods note text, sample wait check text and chapter 2 content were identical before delete, after delete and after undo.
- **Blocked storage (1280 px)**: overriding `Storage.prototype.setItem` to throw leaves all 3 cards and stored cases unchanged, closes the prompt, shows the single line `The case could not be deleted.`, and announces one ask line followed by one error line.
- **390 px**: layout checks passed with undo line + inline prompt open on the `alpha-line.json` card. No sideways scroll at either width: 1280 document width 1280, dialog body `678/678`, list `634/634`; 390 document width 390, dialog body `368/368`, list `340/340`; all cards and buttons stayed inside the dialog and no item or button was clipped.
- **Undo lifetime**: after cancel, the undo line stayed for the 10-second window; after 10.5 seconds it was gone while the deleted case stayed out of the list and storage. Reload showed the two remaining cases with no undo line.
- **Network and errors**: zero outside requests and zero page errors at both widths.

## Pictures

- `screenshots/case_delete_1280.png` — the saved-case list at 1280 px with the inline `Delete this case?` confirmation open under `beta-line.json` and all three cases visible, no sideways scroll.
- `screenshots/case_delete_390.png` — the saved-case list at 390 px with the top `Case deleted.` / **UNDO** line after deleting `beta-line.json` and the inline confirmation open under `alpha-line.json`, no sideways scroll.

## Notes

- The delete and undo state lives only in the open page/dialog; reload keeps the saved-case result but removes any undo line. No server state or report data is changed.
- `~/PersonalBrain` is still missing, so no vault writes were made.
