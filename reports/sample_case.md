# Try a sample case

## What changed

- Added a **Try a sample case** button in the Custom `How to start` box (the empty start state) and in the **Help** panel. Both buttons run the same sample flow. The Help button closes Help first.
- Added `web/js/sample_case.js` with one built-in sample case: the measured ¾″ HDPE A lab pipe from EPA SI Table S1 (inner radius 1.028 cm, wall 0.308 cm) and the four placeholder rows already in the local CSV template (day 0 / 72 h / 12.5 µg/L, day 4 / 24 h / 6.0 µg/L, day 6 / 24 h / not sampled, day 8 / 72 h / 9.0 µg/L; detection limit 0.5 µg/L). The values match the `/selfcheck` `custom_example` case. They are clearly marked as a sample, not real measurements.
- The button fills the normal Custom form (units µg/L, forecast day 57, wait 72 h, budget 3, threshold 5, all five option switches off, flush history confirmed) and runs the normal analysis path: the same client input checks, the same `POST /api/custom/analyze` call, then the usual result, histories, plan and chart. The result is the day-57 forecast **3.16–5.50 µg/L** (median 4.26 µg/L) with a 3-test plan. No outside request is made.
- After the run, one short note sits above the result with a **SAMPLE CASE** tag, the line "Built-in sample, not real measurements. Edit it or press Reset to clear it. It is not saved unless you press Save case." and a **Reset** button. The page scrolls to the result panel for the sample, and the stage, chart and at-a-glance line say "sample case" instead of "your measurements".
- The sample is kept out of saved cases: while it is loaded, the last Custom setup in local storage (`pm-custom-setup`) is not written or cleared, and no case file is created. **Save case** still works the normal way when the user presses it. Case files, Export all cases, Export plan and Report are unchanged.
- The sample passes the same bad-input rules as any other case. Editing a field marks the result stale and runs the normal checks; for example budget `11` disables **Run analysis** with "Lab budget must be a whole number from 0 to 10." **Reset** clears the rows, pipe fields, options, result and the sample note, restores the starting values, moves focus to **Try a sample case**, announces the reset once in the live region, and leaves the saved setup unchanged.
- Loading another example, importing a CSV, opening a case, restoring a saved setup or pressing **Start fresh** clears the sample mark.
- No new dependency was added. `CHANGELOG.md` has the newest entry for **What is new**.

## Files

- `web/js/sample_case.js` — built-in sample data, fill/reset helpers, saved-setup guard, `SAMPLE CASE` note HTML, and the shared sample flow.
- `web/js/app.js` — start-state and Help button wiring, sample run through `runCustom`, Reset handling, note above the result, sample labels and scroll target.
- `web/app.html` — **Try a sample case** button at the top of the Help panel body.
- `web/css/app.css` — sample note, `SAMPLE CASE` tag and Help sample row styles, with phone wrapping.
- `CHANGELOG.md` — newest **In-app change list** entry.
- `tests/test_sample_case.py` — new tests.
- `reports/sample_case.md` — this report.
- `screenshots/sample_case_1280.png`, `screenshots/sample_case_390.png` — sample result with the `SAMPLE CASE` note and Reset button at each width.

## Test result

- New test file: `.venv/bin/python -m pytest -q tests/test_sample_case.py` — 3 passed.
- With the related panel, Help and saved-setup tests: `tests/test_sample_case.py tests/test_whats_new.py tests/test_check_copy.py tests/test_saved_setup.py tests/test_live_region.py` — 12 passed.
- The tests check that both **Try a sample case** buttons exist (Custom start box and Help panel) with local-only wiring; that the sample values match the measured EPA pipe preset, the CSV template rows and the `/selfcheck` `custom_example` answer; that the sample runs through the normal API and that bad edits (wall out of range, history not confirmed, overlapping rows) are refused by the same endpoint; and, in Node with a small fake DOM and a pre-existing saved setup, that pressing the sample fills every form field and row, runs the normal path, shows the normal result and one `SAMPLE CASE` note with a Reset button, leaves the saved setup unchanged (including after an edit), and that Reset clears the rows, fields, result, note and sample flag while the saved setup stays unchanged. It also checks that cancelling the replace question leaves the form as it was.
- Full suite: `.venv/bin/python -m pytest -q` — 445 passed, 2 xfailed, 1 warning (exit 0).
- Doc guard (`tests/test_offline.py` install-note and no-hard-count checks) — 2 passed, 5 deselected, 1 warning (exit 0).
- `node --check web/js/sample_case.js` and `node --check web/js/app.js` — pass.

## Browser check

Checked on the local app (`lab_kit/run_local.py`, port 8043) at 390 × 900 and 1280 × 900 with headless Chromium:

- **Empty start state:** **Try a sample case** is visible inside the Custom `How to start` box, the table has no rows, **Run analysis** is disabled, and `document.documentElement.scrollWidth` equals the viewport width (390 / 1280) with no element outside the viewport.
- **Help:** the panel opens with **Try a sample case** at the top, fully inside the dialog, and the Help body has no sideways overflow at either width.
- **Start-state button:** the form fills with the sample values and four rows, the result callout shows "Day-57 first-draw forecast … 3.16–5.50 µg/L", three plan steps appear, and the `SAMPLE CASE` note with the Reset button is visible above the result. The live region reads `Run finished. Day-57 forecast 3.16–5.50 µg/L.` at both widths.
- **Saved cases:** a saved setup placed in local storage before the run is byte-for-byte unchanged after the sample run, after editing budget to `11` and back to `3`, after Reset, and after a second run from the Help button. No case file is downloaded by the sample; requests go only to the local app; zero requests outside `http://127.0.0.1:8043/`; zero page or console errors.
- **Edit rules:** budget `11` disables **Run analysis** and shows "Lab budget must be a whole number from 0 to 10."; budget `3` enables it again and the sample note stays.
- **Reset:** clears the rows (`No rows yet`), pipe fields and result, removes the note, disables **Run analysis**, returns focus to **Try a sample case**, keeps the saved setup unchanged, and announces `Sample case cleared. Form reset to its starting values.`
- **Help button:** closes Help, fills the form, runs the sample and shows the result and note; the saved setup stays unchanged.

## Pictures

- `screenshots/sample_case_1280.png` — sample result at 1280 px: the `SAMPLE CASE` note with Reset above the day-57 result, with the sample pipe and chart on the left.
- `screenshots/sample_case_390.png` — the same result and note at 390 px with no sideways scroll.

## Vault

`~/PersonalBrain` is not available in this environment, so no vault notes were written.
