# Rename a saved case in All cases

## Result

Each saved case row in **All cases** now has a **RENAME** button. Pressing it opens one small inline field filled with the current name, with **SAVE NAME** and **CANCEL**; Enter saves and Escape cancels. The case data, notes, saved result and date stay unchanged.

## Behaviour

- **Rules:** a blank name is refused with `A case needs a name.`; a name already used by another saved case is refused with `That name is already used.`; spaces at both ends are trimmed. The case-name rules also strip control characters and allow at most 240 characters.
- **Change:** only `case_name` changes in `pm-saved-cases`. The stored case text, note, saved result and saved date are kept as they were.
- **Feedback and undo:** a successful rename shows `Case renamed.` above the table with **UNDO** for 10 s, the same timer pattern used by case delete. **UNDO** restores the old name and announces `Case restored.` The line disappears after 10 s.
- **Order and filters:** a rename updates the row in place. The current sort, filter text, shown count, ticks and row position stay as they are, so the renamed case stays where it was until the list is sorted again.
- **Export and report pack:** both use the updated record, so the exported CSV and the report pack cover, page heading and saved report show the new name. The saved report text itself is unchanged.
- **Accessibility and widths:** the field has a visible label, the RENAME button has the screen-reader name `Rename case <name>`, focus moves to the field on open, returns to the row's RENAME button after save or cancel, and errors are shown in place and announced through the existing live status. Tab order keeps RENAME as a native button. At 390 px and 1280 px the dialog, table, form and cells have zero horizontal overflow.
- **Unchanged:** saving, deleting and exporting cases keep their existing behaviour. No new dependency and no outside request.

## Files changed

- `web/js/cases_all.js`: rename constants and validation helpers, inline field, persistence callback, undo timer, in-place row update, focus and keyboard handling.
- `web/js/cases_import.js`: `renameCase` method stores the trimmed name in `pm-saved-cases`, refuses blank, duplicate, long and blocked-storage renames, keeps every other field and rerenders the saved list.
- `web/js/app.js`: wires the All cases rename callback and undo elements.
- `web/app.html`: hidden `Case renamed.` / `UNDO` line in All cases and a Help paragraph describing **RENAME**.
- `web/css/app.css`: RENAME button, inline form, field, error, undo line, mobile and high-contrast-safe styling.
- `README.md`, `docs/Using PipeMemory.md`, `web/app.html` (Help): document the RENAME flow, rules, undo, order and export/pack behaviour.
- `CHANGELOG.md`: one new line in the version 0.2 entry and the updated suite count.
- `tests/test_case_rename.py` (new): rules, keyboard, undo and timer, order and filters kept, export CSV, report pack with a real saved report, unchanged saved result, storage persistence and blocked storage, markup/docs/changelog/wiring guards.
- `tests/test_all_cases.py`, `tests/test_report_pack.py`: cell-text helpers ignore the new RENAME button text.
- `reports/case_rename.md` (this report).

## Tests and checks

- Focused tests: `14 passed` for `tests/test_case_rename.py`, `tests/test_all_cases.py`, `tests/test_all_cases_sort.py`, `tests/test_report_pack.py`, `tests/test_case_delete.py`, `tests/test_whats_new.py`.
- Full suite: `544 passed, 2 xfailed, 1 warning in 227.98s`.
- `node --check` passed for every file in `web/js/`.
- Doc guards and offline checks rerun after the report and changelog update: passed.
- Headless Chromium at 1280 × 900 and 390 × 844: opened All cases with three saved cases, opened RENAME with the keyboard, checked the filled field and focus, refused blank and used names with the exact lines, cancelled with Escape, saved with Enter and surrounding spaces, confirmed `Case renamed.` + **UNDO**, focus return, storage order and unchanged record fields; zero dialog/table/form/cell/page horizontal overflow, no page errors and no outside requests at either width.
- `~/PersonalBrain` is still missing, so no vault writes were made.

## Screenshots

- `screenshots/case_rename_edit_1280.png` — All cases at 1280 px with the rename field open, filled with the current name and SAVE NAME / CANCEL visible.
- `screenshots/case_rename_done_1280.png` — All cases at 1280 px after the rename, with the trimmed new name, `Case renamed.` and UNDO.
- `screenshots/case_rename_edit_390.png` — the same rename field at 390 px, fitted inside the dialog with no sideways scroll.
- `screenshots/case_rename_done_390.png` — the renamed row and `Case renamed.` + UNDO at 390 px, fitted inside the dialog with no sideways scroll.
