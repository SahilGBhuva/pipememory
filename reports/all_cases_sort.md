# All cases sort and filter

## What changed

- Every column heading in the **All cases** table is now a native button: **Case name**, **Date saved**, **Rows**, **Detection limit**, **Wait check** and **Data check**. The first press sorts ascending, a second press on the same heading flips the direction, and a press on another heading starts ascending there. The header row is never rebuilt, so keyboard focus stays on the pressed heading.
- Sort labels and marks:
  - Case name: `A to Z` / `Z to A`; text sort ignores case.
  - Date saved: `oldest to newest` / `newest to oldest`; dates sort as dates.
  - Rows: `smallest to largest` / `largest to smallest`.
  - Detection limit: `smallest to largest` / `largest to smallest`; the saved unit is shown unchanged, while sorting compares the value in µg/L (`mg/L` × 1000, `ng/L` × 0.001).
  - Wait check and Data check: `A to Z` / `Z to A`.
- A sorted heading shows a visible arrow (`↑` or `↓`, marked `aria-hidden="true"`) and gets `aria-sort="ascending"` or `aria-sort="descending"` on its `<th>`. The button's screen reader name gives the direction, for example `Case name, sorted A to Z` or `Date saved, sorted newest to oldest`. Other headings clear their label, arrow and `aria-sort`.
- Missing `-` values always go last, in both directions. Equal values keep the default newest-first order as a stable tie-break. Before any sort press, the table keeps its existing newest-first order.
- Added a filter row above the table:
  - `Filter by case name` text box keeps cases whose name holds the typed text, ignoring case (leading and trailing spaces are trimmed).
  - Tick box `Only cases that need more samples` keeps cases whose Wait check says `1 more sample is needed.` or `N more samples are needed.`.
  - Both filters work together. Changing a filter keeps the current sort.
- Added a count line above the table, for example `Showing 6 of 20 cases.`. Ticks are keyed to the saved case row, so a tick hidden by a filter is kept. When hidden ticks exist the line adds the total ticked count, for example `Showing 6 of 20 cases. 8 ticked.`.
- When filters keep nothing, the table shows `No case matches that.` and keeps `EXPORT ALL CASES` and `SAVE REPORT PACK` off. With no saved cases it still shows `No saved cases yet.`.
- `EXPORT ALL CASES` and the report pack use the rows as shown, in the sorted and filtered order. The pack takes only shown ticked rows in shown order; its button shows `SAVE REPORT PACK (N)` for shown ticks only and is off when no shown row is ticked. The tick-all box affects shown rows only and never drops hidden ticks.
- Sorting, filtering, ticking and exporting never open a case or write to a saved case. A row click and the case name button still open that case through the normal Open case route.
- All new controls are native buttons, a labelled text input and labelled check boxes, reachable by Tab with visible focus. CSS lets headings wrap inside the fixed table layout; no sideways scroll at 390 px or 1280 px. No new dependency, no import in `web/js/cases_all.js`, no `fetch`, no outside request.
- Files changed: `web/js/cases_all.js`, `web/js/app.js`, `web/app.html`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_all_cases.py`, `tests/test_all_cases_sort.py` (new), `reports/all_cases_sort.md`, `screenshots/all_cases_sort_390.png`, `screenshots/all_cases_sort_1280.png`.
- Existing single-case open, notes, delete, case files, search, run all, charts, methods note, print report, saved report file, report pack, limits, display options, add/edit rows, wait check, long-file speed line, accessibility names and `/selfcheck` are unchanged.

## Tests

- New `tests/test_all_cases_sort.py`:
  1. Fake-DOM walk with synthetic saved cases covering mixed-case names, dates, rows, mixed-unit limits, all wait-check states and missing parts. It checks each of the six columns sorts both ways with the right order, `aria-sort`, arrow and `Case name, sorted A to Z`-style screen reader label; only the active heading is marked; both filters work together with the right count; the empty filter line shows `No case matches that.` with **EXPORT ALL CASES** and **SAVE REPORT PACK** disabled and inert; tick-all touches shown rows only; hidden ticks stay ticked and appear in the count, for example `Showing 3 of 7 cases. 5 ticked.`; export CSV and pack pages follow the current sorted/filtered shown order and keep ticks tied to their cases through sort flips and filter clears; a row click after sorting and filtering still opens the right case and index; and saved records are byte-for-byte unchanged in JSON.
  2. Markup, CSS, wiring and changelog checks: six heading buttons with `data-sort`, filter labels, count line placement, local-only module with no dependency or outside request, native focus/wrapping/mobile/print CSS, app wiring, and changelog words.
- Updated `tests/test_all_cases.py` static checks for the new heading buttons, filter row, count line, exports, app wiring, CSS and changelog while keeping its table/CSV/empty-state/row-click walk.
- Focused tests (`tests/test_all_cases.py`, `tests/test_all_cases_sort.py`, `tests/test_report_pack.py`): **6 passed, 1 warning**.

## Full suite

- Full suite: **528 passed, 2 xfailed, 1 warning in 173.15s**, exit 0.
- Doc-guard tests (`lab_kit_and_readme_install_note` and `docs_have_no_hard_test_count_or_sha`): **2 passed**.

## Browser check

Headless Chromium against a local server on port 8775, seeded with **50 saved cases** at **390 × 900** and **1280 × 900**.

- Opened **All cases** from the import dialog: count line `Showing 50 of 50 cases.`, 50 rows, **EXPORT ALL CASES** on, **SAVE REPORT PACK** off.
- Keyboard only: focused the **Case name** heading and pressed Enter; focus stayed on the button, the label read `Case name, sorted A to Z`, `aria-sort="ascending"`, the arrow was `↑`, and the first rows were `east-lab-12.json`, `east-lab-20.json`, `east-lab-28.json`.
- Keyboard only: ticked the first six rows with Space, then typed `north-well` in the filter box and toggled `Only cases that need more samples` with Space. The table showed 6 `north-well-*` cases whose Wait check was `1 more sample is needed.`, and the count read `Showing 6 of 50 cases. 6 ticked.`.
- Keyboard only: ticked the first two shown rows with Space. The count read `Showing 6 of 50 cases. 8 ticked.` and the pack button read `SAVE REPORT PACK (2)`; 8 ticks total with 6 hidden by the filter.
- Clearing the filter and the tick box with the keyboard restored 50 rows, the count `Showing 50 of 50 cases.`, 8 checked boxes and `SAVE REPORT PACK (8)`, proving hidden ticks stayed kept.
- No sideways scroll or element overflow at either width:
  - 390: page 390/390, dialog 368/368, dialog body 368/368, table 348/348; dialog box 10..380 px inside the 390 px viewport; heading height showed `Detection limit` and `Data check` wrapped to two lines.
  - 1280: page 1280/1280, dialog 918/918, dialog body 918/918, table 874/874; dialog box 180..1100 px inside the 1280 px viewport.
- Zero outside requests, zero page errors, zero console errors at both widths.

## Pictures

- `screenshots/all_cases_sort_390.png` — 390 px view: sorted **Case name** heading with arrow, filter row, `Showing 6 of 50 cases. 8 ticked.`, six wrapped rows, two visible ticks and `SAVE REPORT PACK (2)`.
- `screenshots/all_cases_sort_1280.png` — 1280 px view of the same sorted and filtered table.

## Notes

- The wait check and data check columns sort as text in both directions; missing `-` is last. Detection limit sorting converts units only for comparison; the table and export still show the saved value and unit word for word.
- `~/PersonalBrain` is still missing (`$HOME/PersonalBrain/06-System/System-Map.md` absent), so no vault writes were made.
