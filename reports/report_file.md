# Save report file

## What changed

- Added a **SAVE REPORT FILE** button beside **Print report** on a finished run. The button is in the result action row (`#ch3-diag .rests-on`), is a normal `type="button"` control reachable by Tab, and keeps the existing **Print report** button unchanged.
- The button downloads one self-contained HTML file named `pipememory-report-<case name or date>.html`. If the browser blocks the download, the same HTML is shown in a labelled read-only box with all text selected, with the visible and announced line `Copy the report from the box.`
- Added the local endpoint `POST /api/report-file` in `app.py`. It calls `webapp/report.py:print_report_html(..., report_file=True)`; the existing `print_report_html` default stays unchanged, so `/api/report` and the print report are the same as before.
- The saved file is built from the same report HTML as the print report, so it holds the same words and numbers, including the methods note, all data warnings and the settings that ran, plus case notes and the build/version footer. It removes the auto-print script, adds a top line `Data came from: <file name>` (or the built-in sample / no data file wording when no file was uploaded), and inserts a `Forecast chart` section before the sample plan.
- The chart in the file is plain inline SVG built from the same result numbers as the on-screen chart: measured results as filled circles, non-detects as open circles at the detection limit, the forecast curve as a dashed line (`stroke-dasharray="7 4"`), dark ink on white, with text labels and no colour-only meaning. The file has no outside links, no script tags, no `<img>`/`<image>` tags, no canvas and no request of any kind.
- The uploaded data file itself is not added to the saved file; only the top data-source line names the file. `web/js/report_file.js` handles safe file names (strips paths, extensions and unsafe characters; falls back to the date), the local download, the read-only fallback box with focus and full selection, and one live-region announcement on save and one on fallback. No new dependency was added.
- Existing results, Data check, last run, chart on screen, methods note, print report, Limits, saved cases, search, export, run all saved cases, sample wait check, data warnings and `/selfcheck` are unchanged. No outside request was added.
- Files changed: `webapp/report.py`, `app.py`, `web/js/report_file.js` (new), `web/js/app.js`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_report_file.py` (new), `reports/report_file.md`, `screenshots/report_file_1280.png`, `screenshots/report_file_390.png`.

## File name it makes

- Pattern: `pipememory-report-<case name or date>.html`.
- A browser run of the built-in sample case (no case file or data file name) produced `pipememory-report-2026-12-22.html`.
- A case name is cleaned to letters, digits and hyphens: `../../etc/Evil Case<>:"|?*.json` becomes `pipememory-report-Evil-Case.html`; an empty or dot-only name falls back to `pipememory-report-YYYY-MM-DD.html`.

## Test result

- New test file `tests/test_report_file.py` — 4 tests, all passing:
  1. Runs a Custom case through `/api/custom/analyze`, builds the report file through `/api/report-file`, and checks it holds the same numbers/words as the print report, the exact methods note heading and paragraph, all warnings, the settings that ran, the top data-source line and no raw uploaded data file. Also checks the inline SVG chart, dashed forecast line, non-detect open circle, no outside links, no script tag, no image, no canvas, the print report staying separate, and a 422 error for an invalid state.
  2. Checks the top data-source line for an EPA file name, built-in sample case and no-data-file wording.
  3. Runs a Node stub of `web/js/report_file.js`: checks safe case-name and date fallback file names, the hidden labelled read-only fallback markup, the success path (safe filename, payload without raw file, one save announcement, fallback hidden), the blocked-download path (same HTML in the read-only box, focused, fully selected, exact `Copy the report from the box.` message, one fallback announcement), and a download helper returning `false`.
  4. Checks local-only module wiring, button placement beside **Print report**, Tab-reachable button semantics, read-only fallback and print CSS, no outside URL, and the newest changelog entry.
- Focused run (`test_report_file.py`, `test_result_chart.py`, `test_limits.py`): **9 passed, 1 warning in 3.86s**, exit 0.
- Full suite: **485 passed, 2 xfailed, 1 warning in 255.64s (0:04:15)**, exit 0.
- Doc-guard tests (`tests/test_offline.py -k 'lab_kit_and_readme_install_note or docs_have_no_hard_test_count_or_sha'`): **2 passed, 5 deselected, 1 warning in 1.37s**, exit 0.
- `node --check` passed on `web/js/report_file.js` and `web/js/app.js`; `git diff --check` clean.

## Browser check

Headless Chromium against the local app with a finished built-in sample case:

- **1280 px**: page width 1280, no sideways scroll (`scrollWidth = innerWidth = 1280`); **Print report** at x 1011–1087 and **SAVE REPORT FILE** at x 1093–1221, directly next to it, both visible in the viewport.
- **390 px**: page width 390, no sideways scroll (`scrollWidth = innerWidth = 390`); **Print report** at x 31–107 and **SAVE REPORT FILE** at x 113–241, directly next to it, both visible in the viewport.
- Keyboard: focusing **Print report** and pressing Tab moved focus to `#btn-save-report-file` (`tabIndex = 0`, `type="button"`).
- Save: clicking **SAVE REPORT FILE** made one local call and downloaded `pipememory-report-2026-12-22.html` (16,532 bytes). Exactly one live announcement fired: `Report file saved as pipememory-report-2026-12-22.html.` The fallback stayed hidden and the button was re-enabled.
- Offline open: the downloaded file was opened from `file://` in a browser context with networking off and no outside request. It showed `Methods note`, the full warnings and answer sections, the inline SVG chart (rendered width 776 px), the dashed forecast line and the top line `Data came from: built-in sample case (no data file)`. It had 0 scripts, 0 images, 0 links and 0 external `href`/`src` values.
- Blocked download fallback: with `URL.createObjectURL` forced to throw, clicking **SAVE REPORT FILE** opened the hidden box with the same HTML (16,766 characters), read-only, focused, fully selected (selection 0–16766), with visible message `Copy the report from the box.` and exactly one live announcement of that same line. At 390 px the page had no sideways scroll and the box stayed inside the viewport (right edge 359 of 390).
- Zero outside requests, zero page errors, and no failed report file request across the run.

## Pictures

- `screenshots/report_file_1280.png` — the finished-run result panel at 1280 px with **Print report** and **SAVE REPORT FILE** side by side.
- `screenshots/report_file_390.png` — the same panel at 390 px with both buttons visible and no sideways scroll.

## Notes

- The report file is generated by the local server and downloaded through a Blob link. A blocked download is detected when creating/clicking the download fails or the download helper reports failure; the controller then shows the same HTML in the read-only box instead.
- `~/PersonalBrain` is still missing, so no vault writes were made.
