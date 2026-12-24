# Whole-page accessibility audit — 1280 and 390

## Method

- Walked `/app` with the browser's own accessibility tree (Chromium via Playwright/CDP `Accessibility.getFullAXTree`) at **1280 × 900** and **390 × 1125**. Roles and accessible names below are the values returned by that tree.
- States walked at both widths: Intro dialog, initial EPA lab evidence, chart when shown (390 hides the chart by default behind **SHOW CHART**), Field scenario default, Field scenario with the 5,000-row long file and Data check block, Field while a run is working, Field after cancel, Custom sample case, and the Help, What is new, Check this copy, Limits, Save case, Compare, Import cases, delete confirm, Tour and Run all saved cases dialogs. Solver details was opened at 1280 to check the radial profile chart (the profile is hidden by CSS at 390, as before).
- **235 named entries** were checked in the final table (including the intro dialog and the live regions/alerts that only show in warning or error states): **177 distinct interactive controls** (buttons, links, inputs, selects, sliders; 174 across the 32 main snapshots — 172 at 1280 and 173 at 390 — plus the 3 intro buttons), 7 named tables, 11 named charts/images (including the radial profile), 10 named dialogs (including the intro), 4 named alerts, 10 named live/status regions, 13 named panels/regions, 2 search panels and 1 named working-line timer.
- **No gaps were left**: every button, link, input, select, slider, table, panel, live region, chart/image, dialog and working-line timer in the final walk had a non-empty name and the correct role. No heading level increased by more than one (headings were checked in every snapshot; there are no skipped heading levels). Every table has header cells (`th` in `thead`).
- Browser checks: document width = window width at both **1280** (`1280 = 1280`) and **390** (`390 = 390`), zero outside requests, zero page errors.

## Controls checked

Every control encountered in the accessibility-tree walk is listed below in first-seen order. **pass** = already had a clear role and name; **fixed** = changed in this audit.

| Control | Role | Name | Result |
|---|---|---|---|
| Intro dialog | `dialog` | After a wildfire, which water sample should the lab analyse next? | pass |
| Intro button | `button` | Take the guided demo · 7 steps | pass |
| Intro button | `button` | Use my own data | pass |
| Intro button | `button` | Explore the EPA example | pass |
| Link | `link` | Skip to main form | pass |
| Live region #live-status | `status` | Run and result announcements | fixed |
| Link | `link` | Pipememory | pass |
| Button | `button` | Guided demo | pass |
| Link | `link` | Check this copy | pass |
| Link | `link` | Help | pass |
| Button | `button` | Save case | pass |
| Button | `button` | Compare | pass |
| Button | `button` | Report | pass |
| Button | `button` | Open case | pass |
| Button | `button` | Export all cases | pass |
| Button | `button` | Import cases | pass |
| Button | `button` | Run all saved cases | pass |
| Button | `button` | Export plan | pass |
| Panel .instrument | `region` | Pipe instrument | pass |
| Button | `button` | EPA lab evidence | pass |
| Button | `button` | Field scenario | pass |
| Button | `button` | Custom investigation, your data | pass |
| Button | `button` | Play or pause the simulated history | pass |
| Slider | `slider` | Time in the simulated history | pass |
| Panel #display-prefs | `region` | DISPLAY | pass |
| Image #pipe | `image` | 3D cutaway of the pipe wall, coloured by solver-computed benzene concentration | fixed |
| Button | `button` | Solver details | pass |
| Image #ev-svg | `image` | Measured and forecast benzene concentrations over time | fixed |
| Button | `button` | RESET DISPLAY | pass |
| Search panel #hist-filter | `search` | Find a history | pass |
| Slider | `slider` | Lab budget | pass |
| Image #cand-svg | `image` | Candidate test usefulness scores | fixed |
| Link | `link` | Limits | pass |
| Checkbox | `checkbox` | Use old slow path (comparison only; off by default) | pass |
| Button | `button` | History 1 7.8 d | pass |
| Button | `button` | History 2 18 d | pass |
| Button | `button` | History 3 47 d | pass |
| Button | `button` | History 4 48 d | pass |
| Checkbox | `checkbox` | LARGER TEXT | pass |
| Checkbox | `checkbox` | HIGH CONTRAST | pass |
| Panel #result-chart | `region` | Result chart | pass |
| Select | `combobox` | Pipe experiment | pass |
| Button | `button` | How to read this | pass |
| Panel .rests-on | `region` | What this answer rests on | pass |
| Button | `button` | What does this mean? : Fit quality | pass |
| Panel #methods-note | `region` | Methods note | pass |
| Search input | `searchbox` | Find a history by name or value | pass |
| Button | `button` | Clear | pass |
| Live region #hist-count | `status` | History count | fixed |
| Button | `button` | ● History 1: 231 mg/L for 7.8 days · shown in pipe fits 80% as well as the best match · D 4.53×10⁻⁹ cm²/s · K 23.1 | pass |
| Button | `button` | ● History 2: 299 mg/L for 18 days fits 93% as well as the best match · D 2.94×10⁻⁹ cm²/s · K 24.2 | pass |
| Button | `button` | ● History 3: 439 mg/L for 47 days fits 100% as well as the best match · D 2.36×10⁻⁹ cm²/s · K 24.6 | pass |
| Button | `button` | ● History 4: 439 mg/L for 48 days fits 99% as well as the best match · D 2.55×10⁻⁹ cm²/s · K 22.7 | pass |
| Button | `button` | What does this mean? : Day forecast range | pass |
| Live region .plan-sum | `status` | Plan summary | fixed |
| Button | `button` | What does this mean? : Test plan count | pass |
| Button | `button` | Reveal the measured day-20 EPA value and update | pass |
| Table (EPA benchmark) | `table` | EPA benchmark comparison | fixed |
| Button | `button` | Download investigation plan (.md) | pass |
| Button | `button` | State (.json) | pass |
| Link | `link` | Why this test ↓ | pass |
| Button | `button` | HIDE CHART | pass |
| Table (EPA measured values) | `table` | EPA measured values | fixed |
| Checkbox | `checkbox` | Show held-out EPA measurements on the chart (they stay out of the model) | pass |
| Button | `button` | Print report | pass |
| Button | `button` | SAVE REPORT FILE | pass |
| Button | `button` | Copy note | pass |
| Link | `link` | doi:10.1021/acsestwater.3c00040 | pass |
| Link | `link` | doi:10.23719/1528322 | pass |
| Chart/image | `image` | Result chart: measured results as dots and the simulated forecast curve as a dashed line. Forecast: day 27 · 90% range 1.64–5.58 mg/L (simulated). | pass |
| Checkbox | `checkbox` | use day 0 | pass |
| Checkbox | `checkbox` | use day 1 | pass |
| Checkbox | `checkbox` | use day 2 | pass |
| Checkbox | `checkbox` | use day 3 | pass |
| Checkbox | `checkbox` | use day 6 | pass |
| Checkbox | `checkbox` | use day 7 | pass |
| Checkbox | `checkbox` | use day 8 | pass |
| Checkbox | `checkbox` | use day 9 | pass |
| Checkbox | `checkbox` | use day 10 | pass |
| Checkbox | `checkbox` | use day 13 | pass |
| Checkbox | `checkbox` | use day 14 | pass |
| Checkbox | `checkbox` | use day 15 | pass |
| Checkbox | `checkbox` | use day 16 | pass |
| Checkbox | `checkbox` | use day 17 | pass |
| Checkbox | `checkbox` | use day 20 | pass |
| Checkbox | `checkbox` | use day 21 | pass |
| Checkbox | `checkbox` | use day 22 | pass |
| Checkbox | `checkbox` | use day 23 | pass |
| Checkbox | `checkbox` | use day 24 | pass |
| Button | `button` | History 1 2.7 d | pass |
| Button | `button` | History 2 5.8 d | pass |
| Button | `button` | History 3 17 d | pass |
| Button | `button` | History 4 42 d | pass |
| Button | `button` | Load field data file | pass |
| Checkbox | `checkbox` | Every flush since day 0 is entered above, including flushes that were not sampled (untick "sampled" for those). | pass |
| Select | `combobox` | Pipe | pass |
| Select | `combobox` | What to focus on | pass |
| Select | `combobox` | Threshold | pass |
| Number input | `spinbutton` | How long the water stands before you take the sample | pass |
| Panel #sample-wait-check | `region` | Sample wait check | pass |
| Button | `button` | ● History 1: 41.5 µg/L for 2.7 days · shown in pipe fits 100% as well as the best match · D 2.11×10⁻⁹ cm²/s · K 24.3 | pass |
| Button | `button` | ● History 2: 49.7 µg/L for 5.8 days fits 100% as well as the best match · D 0.68×10⁻⁹ cm²/s · K 21 | pass |
| Button | `button` | ● History 3: 34.6 µg/L for 17 days fits 100% as well as the best match · D 0.78×10⁻⁹ cm²/s · K 26.9 | pass |
| Button | `button` | ● History 4: 24.1 µg/L for 42 days fits 100% as well as the best match · D 3.76×10⁻⁹ cm²/s · K 21.6 | pass |
| Button | `button` | What does this mean? : Sample wait | pass |
| Button | `button` | Run this test (simulated result) and update | pass |
| Table #obs-table (Field; also the 5,000-row read-only long-file table) | `table` | Field observations | fixed |
| Button | `button` | + Add measurement | pass |
| Button | `button` | Recompute | pass |
| Button | `button` | Reset to simulated defaults | pass |
| Chart/image | `image` | Result chart: measured results as dots and the simulated forecast curve as a dashed line. Forecast: day 57 · 90% range 2.21–6.26 µg/L (simulated). | pass |
| Number input | `spinbutton` | Row 1 flush day | pass |
| Select | `combobox` | Row 1 stagnation | pass |
| Checkbox | `checkbox` | Row 1 sampled | pass |
| Text input | `textbox` | Row 1 µg/L | pass |
| Number input | `spinbutton` | Row 1 DL | pass |
| Button | `button` | remove row 1 | pass |
| Panel #data-check | `region` | DATA CHECK | pass |
| Button | `button` | CLEAR FILE | pass |
| Table | `table` | First 5 rows: day and value columns | pass |
| Table | `table` | Sample wait check: one row per wait. The marked row is this case's own wait. | pass |
| Button | `button` | Download table (CSV) | pass |
| Working line #run-working | `timer` | Run working time | fixed |
| Button #run-cancel (visible text CANCEL) | `button` | Cancel run | fixed |
| Button | `button` | History 1 19 d | pass |
| Button | `button` | History 2 29 d | pass |
| Button | `button` | History 3 42 d | pass |
| Button | `button` | History 4 57 d | pass |
| Button | `button` | Try a sample case | pass |
| Button | `button` | Load an example | pass |
| Button | `button` | Load EPA Fig2b lab data | pass |
| Select | `combobox` | Material | pass |
| Select | `combobox` | Fill pipe size from | pass |
| Number input | `spinbutton` | Inner radius | pass |
| Number input | `spinbutton` | Wall thickness | pass |
| Button | `button` | Import CSV | pass |
| Link | `link` | CSV template | pass |
| Table #cu-table (Custom) | `table` | Custom sample observations | fixed |
| Number input | `spinbutton` | Forecast day | pass |
| Number input | `spinbutton` | Lab budget | pass |
| Button | `button` | Run analysis | pass |
| Live region #cu-why | `status` | Run readiness | fixed |
| Panel #cu-sample-note | `region` | SAMPLE CASE | pass |
| Panel #cu-result-panel | `region` | Analysis result | pass |
| Button | `button` | ● History 1: 28.9 µg/L for 19 days · shown in pipe fits 13% as well as the best match · D 3.57×10⁻⁹ cm²/s · K 26.3 | pass |
| Button | `button` | ● History 2: 24.1 µg/L for 29 days fits 51% as well as the best match · D 5.35×10⁻⁹ cm²/s · K 24.6 | pass |
| Button | `button` | ● History 3: 24.1 µg/L for 42 days fits 69% as well as the best match · D 5.61×10⁻⁹ cm²/s · K 22.3 | pass |
| Button | `button` | ● History 4: 24.1 µg/L for 57 days fits 100% as well as the best match · D 4.71×10⁻⁹ cm²/s · K 22.5 | pass |
| Button | `button` | Add this test to my table | pass |
| Checkbox | `checkbox` | My wall thickness is uncertain. Try walls from 0.8× to 1.25× the value you entered (simulated). Off by default. | pass |
| Checkbox | `checkbox` | Estimate the lab noise level from my results. Raise the assumed lab noise if your results vary more than expected (simulated, experimental). Needs 3 or more detected results. Off by default. | pass |
| Checkbox | `checkbox` | Use a larger history ensemble. Try more possible histories for a steadier range. Slower, and needs 3 or more tests with lab results. Off by default. | pass |
| Checkbox | `checkbox` | Water may have flowed between tests (normal use). Allow flowing use between tests (simulated, experimental). Off by default. | pass |
| Checkbox | `checkbox` | Flow may ramp up steadily between tests. Allow a steady rising flow between tests (simulated, experimental). Switches off the flowing-use option above. Off by default. | pass |
| Select | `combobox` | Units | pass |
| Button | `button` | + Add row | pass |
| Button | `button` | Clear table | pass |
| Checkbox | `checkbox` | I confirm the sampling and flushing history. The table lists every flush since day 0, in order, including flushes that were not sampled; the line was not in normal use between them unless a flowing-use option is ticked. | pass |
| Button | `button` | Reset | pass |
| Link | `link` | Pipe: | pass |
| Link | `link` | Results: | pass |
| Link | `link` | Run: | pass |
| Chart/image | `image` | Result chart: measured results as dots and the simulated forecast curve as a dashed line. Forecast: day 57 · 90% range 3.16–5.50 µg/L (simulated). | pass |
| Number input | `spinbutton` | Row 1 stand time (h) | pass |
| Text input | `textbox` | Row 1 result (µg/L) | pass |
| Number input | `spinbutton` | Row 1 DL (µg/L) | pass |
| Number input | `spinbutton` | Row 2 flush day | pass |
| Number input | `spinbutton` | Row 2 stand time (h) | pass |
| Checkbox | `checkbox` | Row 2 sampled | pass |
| Text input | `textbox` | Row 2 result (µg/L) | pass |
| Number input | `spinbutton` | Row 2 DL (µg/L) | pass |
| Button | `button` | remove row 2 | pass |
| Number input | `spinbutton` | Row 3 flush day | pass |
| Number input | `spinbutton` | Row 3 stand time (h) | pass |
| Checkbox | `checkbox` | Row 3 sampled | pass |
| Text input | `textbox` | Row 3 result (µg/L) | pass |
| Number input | `spinbutton` | Row 3 DL (µg/L) | pass |
| Button | `button` | remove row 3 | pass |
| Number input | `spinbutton` | Row 4 flush day | pass |
| Number input | `spinbutton` | Row 4 stand time (h) | pass |
| Checkbox | `checkbox` | Row 4 sampled | pass |
| Text input | `textbox` | Row 4 result (µg/L) | pass |
| Number input | `spinbutton` | Row 4 DL (µg/L) | pass |
| Button | `button` | remove row 4 | pass |
| Dialog | `dialog` | PIPEMEMORY quick guide | pass |
| Button | `button` | Check this copy | pass |
| Button | `button` | What is new | pass |
| Button | `button` | Close | pass |
| Chart/image | `image` | Custom form: pipe inputs and short option labels | pass |
| Chart/image | `image` | Answer box with forecast range and next test | pass |
| Chart/image | `image` | One-page lab report | pass |
| Chart/image | `image` | Two saved cases side by side | pass |
| Dialog | `dialog` | What is new | pass |
| Dialog | `dialog` | Check this copy | pass |
| Dialog | `dialog` | Limits | pass |
| Button | `button` | CLOSE | pass |
| Button | `button` | PRINT LIMITS | pass |
| Button | `button` | COPY LIMITS | pass |
| Panel | `region` | What the tool does | pass |
| Panel | `region` | What it assumes | pass |
| Panel | `region` | What it cannot tell you | pass |
| Panel | `region` | When to look again | pass |
| Dialog | `dialog` | Save case | pass |
| Text input | `textbox` | File name | pass |
| Text input | `textbox` | Note (optional) | pass |
| Button | `button` | Cancel | pass |
| Button | `button` | Save file | pass |
| Dialog | `dialog` | Compare two cases | pass |
| Button | `button` | Case A file | pass |
| Button | `button` | Case B file | pass |
| Live region #compare-msg | `status` | Compare status | fixed |
| Dialog | `dialog` | Import cases | pass |
| Live region #cases-import-summary | `status` | Import summary | fixed |
| Search panel .saved-search | `search` | Search saved cases | pass |
| Search input | `searchbox` | Search saved cases | pass |
| Button | `button` | EDIT NOTE | pass |
| Saved-case delete button .import-case-delete (example name; label is Delete case <name>) | `button` | Delete case keyboard-case.json | fixed |
| Button | `button` | YES, DELETE | pass |
| Button | `button` | CANCEL | pass |
| Dialog #tour (current step heading via aria-labelledby="tour-h") | `dialog` | The wildfire is gone, but the pipes remember. | fixed |
| Button | `button` | Back | pass |
| Button | `button` | Next | pass |
| Dialog | `dialog` | Run all saved cases | pass |
| Table | `table` | Saved cases: one row per case | pass |
| Link | `link` | PIPEMEMORY home | pass |
| Button | `button` | SHOW CHART | pass |
| Image #profile-svg (Solver details; hidden at 390 by CSS) | `image` | Radial benzene concentration profile in the pipe wall, now | fixed |
| Live region #cases-export-status | `status` | Saved cases export status | fixed |
| Live region #case-note | `status` | Case note | fixed |
| Live region #hist-empty | `status` | History search result | fixed |
| Live regions #field-wait-warn, #cu-wait-warn, #cu-prewarn | `status` | Sample wait warning | fixed |
| Alert #field-file-error | `alert` | Data file error | fixed |
| Alert #methods-note-status | `alert` | Methods note error | fixed |
| Alert #wait-check-status | `alert` | Sample wait check error | fixed |
| Alert in Custom analysis errors | `alert` | Analysis error | fixed |

## Fixes made

1. **Field observations table** — added `aria-label="Field observations"` to `#obs-table`, including the read-only 5,000-row long-file table. The table already had column headers; it now has a clear name and retains its header cells.
2. **Other unnamed tables** — added names to the EPA measured-values table (`aria-label="EPA measured values"`), the Custom sample table (`#cu-table`, `aria-label="Custom sample observations"`), and the EPA benchmark table (`aria-label="EPA benchmark comparison"`). All retain their header cells.
3. **Charts and images** — gave `#pipe` `role="img"` with its existing label (`3D cutaway of the pipe wall, coloured by solver-computed benzene concentration`), and gave `#ev-svg` (`Measured and forecast benzene concentrations over time`), `#cand-svg` (`Candidate test usefulness scores`) and `#profile-svg` (`Radial benzene concentration profile in the pipe wall, now`) `role="img"` and a clear `aria-label`.
4. **Tour dialog** — added `aria-labelledby="tour-h"` to `#tour`, so its dialog name is the current step heading instead of empty.
5. **Working line and CANCEL** — the working line is now `role="timer"` with `aria-label="Run working time"` (still not a live region; it does not announce every second), and the cancel button has `aria-label="Cancel run"` while keeping its visible `CANCEL` text.
6. **Saved-case delete button** — its accessible name is now exactly `Delete case <name>` (for example `Delete case keyboard-case.json`), using the case's name and falling back to `Unnamed case`. The visible button text remains `DELETE`; other buttons and all case data are unchanged.
7. **Named live/status regions** — added clear names to `#live-status` (`Run and result announcements`), `#hist-count` (`History count`), `#hist-empty` (`History search result`), `.plan-sum` (`Plan summary`), `#cu-why` (`role="status"`, `Run readiness`), `#field-wait-warn` / `#cu-wait-warn` / `#cu-prewarn` (`Sample wait warning`), `#case-note` (`Case note`), `#cases-export-status` (`Saved cases export status`), `#compare-msg` (`Compare status`) and `#cases-import-summary` (`Import summary`). Existing live-region timing/announcement behaviour is unchanged.
8. **Named error alerts** — added labels to the four alert regions: `Data file error` (`#field-file-error`), `Analysis error` (Custom analysis error), `Methods note error` (`#methods-note-status`) and `Sample wait check error` (`#wait-check-status`).
9. **Focus is never dropped to nothing** — while doing the keyboard pass, places where a re-render removed the focused control were found and fixed: Field file load (success and failure) returns focus to `#field-file-load`; Custom CSV import returns focus to `#cu-import`; a finished Custom run returns focus to `#cu-run`; a finished Field run returns focus to `#rerun`. In `run_status.js`, cancelling — or finishing while focus is on **CANCEL** — returns focus to the run button; if focus was elsewhere, it is not stolen.
10. **Tests** — added `tests/test_a11y_audit.py` (4 tests) covering fixed names/roles, table names and headers, named charts/images, live/status and alert labels, the `Delete case <name>` label, working-line/cancel labels, focus restoration on file load/import/run, and focus return on cancel/finish. Existing tests were kept passing.

No CSS was changed, no feature or number was changed, no new dependency was added and no outside request is made. The only markup edits are accessibility names/roles, the Tour's `aria-labelledby`, and the focus-restore lines described above.

## Keyboard-only pass

One full pass with keyboard keys only at 390 px, in this order:

1. **Load a file** — opened **Custom** → **Import CSV** with the file chooser (`/tmp/custom_template.csv`, the built-in template format); 4 rows loaded; focus returned to **Import CSV**.
2. **Run** — entered radius/wall, ticked **Use a larger history ensemble** and the history confirmation, pressed **Run analysis**; the working line showed `Working. 1 s.` and the run completed (`Run finished. Day-57 forecast 2.03–5.26 µg/L. 3 tests in the plan.`), with focus back on **Run analysis**.
3. **Cancel a run** — ran again with the larger ensemble; after `Working. 1 s.` appeared, one **Tab** reached **Cancel run**; **Enter** gave `Run cancelled.`; focus returned to **Run analysis**.
4. **Save a case** — **Save case** (42 Tab steps from the run button, wrapping once through the browser's Tab cycle), typed `keyboard-case.json`, **Save file**; download happened, dialog closed, focus returned to **Save case**, and the case was saved locally.
5. **Delete it** — **Import cases** was used with an export CSV to open the saved-case list; the delete button's accessible name was `Delete case keyboard-case.json`. **Enter** opened `Delete this case?`; **Escape** closed the confirm and returned focus to that delete button with the case still present; **Enter** again + **Tab** to **YES, DELETE** + **Enter** deleted it and moved focus to the saved list.
6. **Undo** — **Tab** to **UNDO** + **Enter** restored the case.
7. **Open the chart** — closed Import cases with **Escape** (focus returned to **Import cases**), tabbed to **SHOW CHART** and pressed **Enter**; the chart opened and its named image appeared (`HIDE CHART` label then shown).
8. **Change display** — tabbed to **LARGER TEXT** and pressed **Space**; it became checked and the page gained the `display-large-text` class.
9. **Export** — tabbed to **Export plan** and pressed **Enter**; the plan downloaded as `pipememory_custom_investigation_plan.md`.
10. **Run all** — tabbed to **Run all saved cases** and activated it with the keyboard; chose `keyboard-case.json`; the Run all dialog opened with 1 row and summary `1 case run, 0 skipped`; **Escape** closed it and returned focus to **Run all saved cases**.

Every target was reached by Tab; every action left focus on a named control, dialog or list (never the document body after an action). The only body focus seen was the browser's normal one-step wrap while tabbing past the last footer control back into the page.

## Width, request and heading checks

- **1280**: document width 1280 = window width 1280; zero outside requests; zero page errors; result chart image named; Solver details shows the named radial profile image (`250 × 96`).
- **390**: document width 390 = window width 390; zero outside requests; zero page errors; result chart hidden by default behind **SHOW CHART** and present with its image name after opening; radial profile hidden by CSS as before (still has `role="img"` and its name in markup).
- **Headings**: no level was skipped in any snapshot (top-level sections are `h2`, subsections `h3`; dialogs use `h2`/`h3`).
- **Tables**: 7 unique tables, all with header cells (`th` in `thead`) and an accessible name.

## Tests run

- New: `.venv/bin/python -m pytest -q tests/test_a11y_audit.py` — 4 passed.
- Focused existing accessibility/feature tests passed (keyboard/screen-reader, working line/cancel, case delete, import cases, live region, display options, result chart, data check, long files, limits, case search).
- Full suite: `.venv/bin/python -m pytest -q` — **500 passed, 2 xfailed**.
- Doc guard: `.venv/bin/python -m pytest -q tests/test_offline.py -k "lab_kit_and_readme_install_note or docs_have_no_hard_test_count_or_sha"` — **2 passed**.

## Pictures

- [screenshots/a11y_audit_1280.png](../screenshots/a11y_audit_1280.png) — Custom sample case at 1280 px: named pipe image, forecast chart, displayed result/chart controls and navigation; document width equals window width.
- [screenshots/a11y_audit_390.png](../screenshots/a11y_audit_390.png) — same page at 390 px: stacked header/controls, named pipe image, chart and the Display controls with no sideways scroll.

## PersonalBrain

`~/PersonalBrain` is still missing on this machine, so no vault writes were made.
