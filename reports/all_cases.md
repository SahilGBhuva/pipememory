# All cases panel

## What changed

- Added an **All cases** button in the saved case list area, inside the **Import cases** dialog, next to the saved case search box (`#cases-search`, `#cases-search-clear`, `#btn-all-cases`). The existing saved case list, search, Clear button, counts and empty lines are unchanged.
- Added a named **All cases** dialog (`#all-cases-dlg`, `aria-labelledby="all-cases-h"`, `tabindex="-1"`, `class="help-dlg all-cases-dlg"`) with a real table, caption (`All saved cases: one row per case`), six column headings with `scope="col"`, one row per saved case, and a **Close** button. It is hidden in print CSS.
- The new local module `web/js/cases_all.js` reads the saved cases already stored on this device in `pm-saved-cases`. It has no import, no dependency, no `fetch` and no outside request. `web/js/app.js` wires it to `importCases.saved()` and the normal **Open case** route.
- Table columns and values:
  - **Case name** — the saved case name, or `-` when missing. Long names wrap inside the cell; the full name is on the button `title` (hover) and in the screen reader name `Open case <full name>`.
  - **Date saved** — the date part (`YYYY-MM-DD`) of the saved time, or the saved case file time if the record has none, or `-` when missing. No time is shown.
  - **Rows** — the saved row count, or the row count inside the saved case file if the record lacks it, or `-` when missing.
  - **Detection limit** — the saved limit and its saved unit together, for example `0.5 ug/L` or `0.24 mg/L`, exactly as stored. If either part is missing the cell shows `-`; no unit or value is guessed and no conversion is done.
  - **Wait check** — short words worked out from the saved case file with the same rules as the sample wait check samples line, using the requested short wording: `Enough samples are in hand.` when there are at least 6 sampled rows and no gap over 60 days; `1 more sample is needed.` or `N more samples are needed.` when fewer than 6 are sampled; `The data cannot say yet.` when a gap between starts is over 60 days. EPA cases and cases with no saved rows or settings show `-`.
  - **Data check** — `Pass` for a saved `pass` status, `Warning` for a saved `warning` status, and `-` when missing or `unknown`. If the status field is absent but the saved case file is present, the diagnostics decide `Pass` or `Warning`; with no case file the cell stays `-`.
- Rows are ordered newest saved first by saved time. Cases with no saved time are last, in their stored order.
- Clicking any row, or the case name button, closes the All cases panel, then opens that saved case through `POST /api/case/open` with its `case_text` and the existing `applyOpenedCase` path. This is the same rerun path as **Open case**: the forecast is rerun, the import dialog closes, and the page shows the opened case with the normal toast and announcement. A row with no saved case text shows `This saved case has no rows or settings.` as an error toast and announcement and changes nothing.
- Added **EXPORT ALL CASES** inside the panel. It saves one file named `pipememory-all-cases-<date>.csv` (UTC date, for example `pipememory-all-cases-2026-12-23.csv`) with the same six column names as the table plus a `Note` column holding the full note, not shortened. The file uses plain commas and quotes with standard CSV quoting and `\n` line endings, so Excel opens it. The download button is disabled and does nothing when there are no saved cases.
- With no saved cases the panel shows the exact line `No saved cases yet.` and keeps **EXPORT ALL CASES** off.
- Panel CSS uses a fixed-layout table with `overflow-wrap: anywhere`, `word-break: break-word` and `white-space: normal`, wraps the case name, uses the display text scale, and narrows the column widths and padding below 760 px so the six columns stay readable at 390 px with no sideways scroll. **Close**, Escape and backdrop click close it and return focus to **All cases**.
- Files changed: `web/js/cases_all.js` (new), `web/js/app.js`, `web/app.html`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_all_cases.py` (new), `reports/all_cases.md`, `screenshots/all_cases_390.png`, `screenshots/all_cases_1280.png`.
- Existing single case open, notes, delete with undo, case files, case search, run all, charts, methods note, print report, saved report file, limit units, display options, add and edit rows, wait check, speed line, accessibility names and `/selfcheck` are unchanged.

## Test result

- New test file `tests/test_all_cases.py`: **2 passed**.
  1. Builds real saved cases through `/api/cases/analyze` + `/api/case/save` (a 7-row Field case with a 157-character name, a sparse warning Custom case, a 5-sample Custom case, an EPA case, a 4-row Custom case with 3 samples, and partial records with missing parts) and runs a fake-DOM walk: all 8 cases have one row with the right six cells; missing parts show `-`; newest-first order; the long name is full in the button `title` and `aria-label`; a row click passes that record to the open callback and closes the panel; the case name button opens its own case; the exported CSV has the same header, rows and full notes as the table; with no cases the line `No saved cases yet.` shows, the export button is disabled and does nothing; Escape closes and returns focus.
  2. Checks the button position beside the saved search box, existing saved list markup, named dialog and table headings, caption, disabled export and empty line, local-only module with no dependency or fetch, app wiring to `/api/case/open` and `applyOpenedCase`, CSS wrapping/mobile/print rules, and changelog words.
- Focused existing checks passed: case search, saved case file, run all, import, delete, accessibility audit and offline (**25 passed**); display options, keyboard and screen reader, limit units, limits, report file, result chart, run speed and What is new (**28 passed**).
- Full suite: **524 passed, 2 xfailed, 1 warning in 225.56s**, exit 0.
- Doc-guard tests (`lab_kit_and_readme_install_note` and `docs_have_no_hard_test_count_or_sha`): **2 passed**.

## Browser check

Headless Chromium against a fresh local server on port 8774 at **390 × 844** and **1280 × 900**, seeded with four saved cases: a 7-row Field case with a 157-character name and a long quoted note, a sparse warning case, a passing Custom case with 3 of 4 samples, and a partial case with every missing part. The four rows shown at both widths were:

| Case name | Date saved | Rows | Detection limit | Wait check | Data check |
| --- | --- | --- | --- | --- | --- |
| `north-well-07, "deep" sample long-name-…-end.json` | `2026-12-23` | `7` | `0.5 ug/L` | `Enough samples are in hand.` | `Pass` |
| `gap-well.json` | `2026-12-22` | `6` | `0.5 ug/L` | `The data cannot say yet.` | `Warning` |
| `south-well-01.json` | `2026-12-20` | `4` | `0.5 ug/L` | `3 more samples are needed.` | `Pass` |
| `partial-well.json` | `2026-12-19` | `-` | `-` | `-` | `-` |

- At both widths: page `scrollWidth` equals the viewport width; the dialog, dialog body and table have equal `scrollWidth` and `clientWidth`; the **All cases** button sits inside the saved search row (at 390 px its right edge is 365 px inside the 390 px viewport).
  - 390: page 390/390, dialog 368/368, dialog body 368/368, table 348/348.
  - 1280: page 1280/1280, dialog 918/918, dialog body 918/918, table 874/874.
- The long name shows whole, wraps in the cell, and matches the button `title` and `aria-label` (`Open case <full name>`) at both widths.
- **EXPORT ALL CASES** downloaded `pipememory-all-cases-2026-12-23.csv` at both widths. Parsing the downloads shows header `Case name,Date saved,Rows,Detection limit,Wait check,Data check,Note`, 4 data rows whose first six cells match the screen table exactly, and the full note text including commas and doubled quotes; no `\r` and a final `\n`.
- Clicking a non-button cell on the first row opened that Field case: `POST /api/case/open` returned 200, the All cases and Import cases dialogs closed, the mode became `field`, the case file name was the full long name, and the toast read `Case opened. The forecast was rerun.`.
- Empty state at 390: no rows, `No saved cases yet.` visible, **EXPORT ALL CASES** disabled, page 390/390.
- Zero outside requests, zero page errors, zero console errors and zero responses at or above 400 during the 390, 1280 and empty checks.
- Also checked at 390 with **larger text** and **high contrast** on: page 390/390, dialog 368/368, dialog body 368/368, table 348/348, the All cases button stays inside the saved search row, the saved-search input keeps 138 px, and there are no page errors or failed responses.

## Pictures

- `screenshots/all_cases_390.png` — the All cases panel at 390 px: all six headings readable, the long case name wrapped, dates and values readable, no sideways scroll.
- `screenshots/all_cases_1280.png` — the same panel at 1280 px with the full four-row table.

## Notes

- The All cases button sits in the saved case list area inside the **Import cases** dialog, as requested. That dialog opens after an import or **OPEN CASE FILE**; no existing way of opening the saved case list or search was changed.
- Saved cases that came from an imported CSV summary have no observation rows or settings. They still get a table row with `-` in the cells whose parts are missing; clicking such a row gives the plain line `This saved case has no rows or settings.` and changes nothing.
- `~/PersonalBrain` is still missing, so no vault writes were made.
