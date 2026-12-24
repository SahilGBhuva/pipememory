# Sample wait check

## What changed

- Added a **Sample wait check** section on a finished Field or Custom case, in chapter 3 under the result diagnostics (`#sample-wait-check-host`). A finished result keeps a snapshot of the exact inputs and options used for it, so the check always matches the forecast shown on screen.
- The check reruns that same case at a short set of sample waits:
  - the case's own wait;
  - the case's own wait plus 24 hours;
  - plus 72 hours;
  - plus 168 hours;
  - and the 2000-hour cap.
  Each wait is capped at 2000 hours, as the input rules already say, and duplicate waits are shown once. A case at the default 72 hours gives **five rows**: 72, 96, 144, 240 and 2000 hours. A case at 1950 hours gives 1950, 1974 and 2000 hours. The server refuses a wait above 2000 hours with the usual input rule.
- The server endpoint is `POST /api/sample-wait-check` in `app.py`, with the calculation in `webapp/casefile.py` (`wait_check_waits`, `sample_wait_check`, `sample_wait_csv`, `wait_check_help`). It validates the same scenario, inputs and options with `validate_parts()` and reruns each wait with the same `run_case()` path used by **Open case** and **Run all saved cases**. It works for Field and Custom cases. EPA lab evidence is not changed: its extraction days are fixed, so it has no sample wait input and the section is not shown there (the endpoint returns a plain refusal if asked for EPA).
- The table has a caption (`Sample wait check: one row per wait. The marked row is this case's own wait.`), three real column headings with `scope="col"`, and one row per wait:
  - **Sample wait (hours)** — for example `72`.
  - **Day forecast range** — for example `Day 57: 3.16–5.50 µg/L`, using the same range rounding and unit wording as the main forecast.
  - **Change from own wait (low / high)** — how far the low end and the high end of the forecast range move from the case's own wait, in the unit the forecast uses, for example `+0.09 / +0.30 µg/L`. The own-wait row is `0.00 / 0.00 µg/L`.
- The row for the case's own wait is marked with a teal band, bold text, a teal left edge, `class="wait-row own"` and `aria-current="true"`. Its day forecast range matches the main forecast exactly (verified for the sample case: `Day 57: 3.16–5.50 µg/L`).
- One plain help line under the table uses the same teal-band style as the other result help text. It says: "The change column shows how far the low and high ends of the day forecast range move from the case's own wait, in µg/L. A shift under 0.05 µg/L at both ends makes no real difference to these numbers." When every longer-wait row stays under that threshold, the server adds: "A longer wait makes no real difference for this case." The line describes numbers only and makes no claim about the water.
- Added a **Download table (CSV)** button in the section. It saves `pipememory_sample_wait_check.csv` with the same three column names and the same row values shown on screen. The file has one header row and one row per wait, with no extra columns or limit lines.
- Screen reader and keyboard: the section is labelled by its `Sample wait check` heading; the loading state says `Checking longer waits...`; after the check ends the live region gets one announcement such as `Sample wait check: 5 waits checked.`; the CSV button is a normal focusable button. A new case or a changed result starts a new check and announces once; switching tabs, reopening the same inputs, or redrawing the page does not announce again.
- The main forecast is not changed by the extra waits. The server copies the inputs for each wait, never edits the caller's inputs or the case's own result, and the own-wait row matches a normal rerun. In the browser check the main result box text was identical before and after the wait check finished.
- No change was made to the main forecast calculation or wording, the words of any existing report, the print layout, `/selfcheck`, saved-case export, or Run all saved cases. The print report page has no wait-check controls; the section host is hidden in the app print CSS. No new dependency was added; `web/js/wait_check.js` is local only and makes no outside request.
- Files changed: `webapp/casefile.py`, `app.py`, `web/js/wait_check.js` (new), `web/js/app.js`, `web/app.html`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_sample_wait_check.py` (new), `reports/sample_wait_check.md`, `screenshots/sample_wait_check_1280.png`, `screenshots/sample_wait_check_390.png`.

## Test result

- New test file: `tests/test_sample_wait_check.py` — 4 tests:
  1. Runs a Custom case at 72 hours through `/api/custom/analyze`, then asks `/api/sample-wait-check`: gets five rows (72, 96, 144, 240, 2000 hours); checks the own-wait row is marked and its day forecast range equals the main forecast (`Day 57: 3.16–5.50 µg/L`); checks the caller's inputs are unchanged and the main forecast is unchanged after the extra waits; parses the CSV and finds the same header and the same five rows and values as the screen, with no extra columns or limit lines.
  2. Runs a Custom case at 1950 hours: checks the waits are capped at 2000 hours (1950, 1974, 2000) and the own row matches its main forecast; checks Field mode gives five rows with its own wait and matching range; checks a 1990-hour case gives 1990 and 2000 hours.
  3. Checks the plain help line's ordinary and no-real-difference wording, checks it makes no water claim, and checks EPA and a 2001-hour wait are refused with plain reasons.
  4. Checks the section host, caption, three `scope="col"` headings, own-row marking, CSV button, local-only module with no dependency, print report unchanged, and a fake-DOM walk: five rows rendered, own row marked, one announcement on completion, CSV download equals the returned CSV, repeated refresh does not announce again, a new case announces once more, and clearing hides the section.
- Focused run: **31 passed, 1 warning** (`tests/test_sample_wait_check.py`, `tests/test_run_all_cases.py`, `tests/test_result_help.py`, `tests/test_keyboard_and_screen_reader.py`, `tests/test_whats_new.py`, `tests/test_case_file.py`).
- Doc-guard tests: **2 passed, 5 deselected**.
- Full suite: **464 passed, 2 xfailed, 1 warning in 257.24s**, exit 0.
- Browser check in headless Chromium at **1280** and **390** px with the local app and the built-in Custom sample case (72-hour wait):
  - The section appears after the run with the title `Sample wait check`, caption, and headings `Sample wait (hours)`, `Day forecast range`, `Change from own wait (low / high)` (all `scope="col"`).
  - Five rows: `72 · Day 57: 3.16–5.50 µg/L · 0.00 / 0.00 µg/L` (own row, `aria-current="true"`), `96 · 3.26–5.80 · +0.09 / +0.30`, `144 · 3.35–6.17 · +0.18 / +0.67`, `240 · 3.36–6.62 · +0.20 / +1.12`, `2000 · 1.48–6.52 · -1.69 / +1.02` (all ranges `Day 57:` in µg/L).
  - Live region changes: `Run started`, then the main run line, then `Sample wait check: 5 waits checked.` once.
  - **Download table (CSV)** downloads `pipememory_sample_wait_check.csv` with 6 lines (header plus five rows) matching the table values.
  - The main result box text before and after the wait check is identical (`3.16–5.50 µg/L`).
  - No sideways scroll in the page, host, section or table: at 1280 page 1280/1280, host 452/452, table 451/452; at 390 page 390/390, host 354/354, table 353/354, section from x 18 to 372.
  - Switching to EPA clears the section. Zero outside requests, zero page errors, zero console errors.

## Pictures

- `screenshots/sample_wait_check_1280.png` — the Sample wait check section at 1280 px: heading, five-row table with the marked own-wait row, plain help line and **Download table (CSV)** button.
- `screenshots/sample_wait_check_390.png` — the same section at 390 px, fitted inside the phone viewport with no sideways scroll.

## Notes

- The section is shown on finished Field and Custom cases. EPA lab evidence has fixed extraction days and no sample wait input, so it is not shown there.
- `~/PersonalBrain` is still missing, so no vault writes were made.
