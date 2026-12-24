# First-run walk-through report

Date: 2026-12-23. Version stayed **0.2**. Branch: `freebuff/real-data-safety-fixes`. Work started from commit `f33c366`.

`~/PersonalBrain` is still missing, so I made no vault writes and kept the Personal Brain write pending.

## What I did

- Used a real Chromium browser through the preview controls. I cleared all app storage, cache, and saved cases before each width pass, so both runs started from an empty profile with no saved data.
- Widths: **1280×900** and **390×844**.
- Loaded two files I made for this check:
  - `lab_walk.csv`: 8 rows, `day,stagnation_hours,value,detection_limit`, days 0 to 90, 72 h stagnation, 0.5 µg/L limit.
  - `lab_walk.xlsx`: the same 8 rows, first sheet named `Walk sheet`.
  - These are made-up walk-through files, not real lab measurements.
- Loaded `problems.csv` (a made-up file with `not-a-number` in row 2) to open Data problems.
- Followed the path by clicking and typing in the page. For file inputs, the native operating-system file picker was driven by the browser test bridge (`setInputFiles`); the app's normal file input change path then ran.
- Took screenshots of each screen at both widths into `screenshots/first_run_walk/`.

## Screen-by-screen results

Each screen is marked `clear`, `slow` or `stuck`. `slow` means a person can still find the next step, but with extra effort or confusion. `stuck` means no way forward, a message that does not say what to do, or a button that does nothing.

| # | Screen | What I did | What the screen said | Could a new person tell what to do next without the docs? | Mark | Pictures |
|---|---|---|---|---|---|---|
| 01 | Home / empty profile | Opened the app with empty app storage at each width. | Showed the landing choices (`Take the guided demo · 7 steps`, `Use my own data`, `Explore the EPA example`) and the mode tabs at the top. | The mode tabs are visible, but the landing page does not name **Field scenario** or **TRY AN EXAMPLE**. A person has to scan the top tabs to find Field. | `slow` | `01-home-1280.png`, `01-home-390.png` |
| 02 | Your first run panel, first look | Chose Field scenario. At 390 clicked **SHOW STEPS**. | `Your first run`, `2 of 4 done`. Steps 1 and 2 were `Not done`; steps 3 and 4 were already ticked `Done`. Step 1 offered **TRY AN EXAMPLE**, **LOAD A FILE**, **MAKE A SHEET FROM THE EXAMPLE** (`Saves pipememory-example.xlsx.`). At 390 the steps were collapsed under **SHOW STEPS**. | Yes. The first action is visible: **TRY AN EXAMPLE** at 1280, or **SHOW STEPS** then **TRY AN EXAMPLE** at 390. The pre-ticked steps 3 and 4 before doing anything are confusing but do not block the path. | `slow` | `02-first-run-1280.png`, `02-first-run-390.png`, `02b-first-run-steps-390.png` |
| 03 | TRY AN EXAMPLE | Pressed **TRY AN EXAMPLE**. | `Data check`, `Field data file: Example data (40 made-up rows)`, `Data looks ready.`, `Rows read: 40 · First day: 0 · Last day: 214`; first 5 rows shown. Live line said this is example data, not your own data. First run moved to `3 of 4 done`; **Save case** was off and its title said it is off while example data is loaded. | Yes. Step 4 says **RUN THE CHECK**, and the result area says the data changed. | `clear` | `03-example-1280.png`, `03-example-390.png` |
| 04 | Real CSV of my own | Loaded `lab_walk.csv` through the Field file input. | `Field data file: lab_walk.csv`, `Data looks ready.`, `Rows read: 8 · First day: 0 · Last day: 90`, `No data warnings.` Toast: `Loaded 8 measurements from lab_walk.csv`. Glance: `The data changed. Run again.` | Yes. Step 4 guides focus to **Recompute**. | `clear` | `04-real-csv-1280.png`, `04-real-csv-390.png` |
| 05 | Real `.xlsx` of my own | Loaded `lab_walk.xlsx` through the Field file input. | `Field data file: lab_walk.xlsx`, `Sheet read: Walk sheet`, `Data looks ready.`, `Rows read: 8 · First day: 0 · Last day: 90`. Live line named the sheet. | Yes. It clearly names the sheet and says the data is ready; next is **Recompute**. | `clear` | `05-real-xlsx-1280.png`, `05-real-xlsx-390.png` |
| 06 | Run | Pressed **RUN THE CHECK** in the first-run panel (focus moved to **Recompute**), then pressed Enter. | Answer: `day-99 forecast`, `0.724–1.000 µg/L (90% interval, simulated)`, `next test: flush on day 93, 3 d stagnation`. First run showed `4 of 4 done`, `Your first run is done.` and **HIDE THIS**. Sample wait check showed `5 waits checked.` | Yes. Answer, next test, wait check and the done state are all visible. | `clear` | `06-run-1280.png`, `06-run-390.png` |
| 07 | Fixed waits and Field wait control | Checked the Field wait input and the stagnation choices. | `How long the water stands before you take the sample` had `72` hours, range 1–2000. Stagnation choices were fixed at `8 h`, `24 h`, `2 d`, `3 d`. | Yes. Label and fixed choices are clear. | `clear` | `07-fixed-waits-1280.png`, `07-fixed-waits-390.png` |
| 08 | Long wait warning | Changed Field wait from 72 to 200 hours and pressed Tab. | Warning appeared: `Past 168 hours the middle can sit low in one run. It is not low on average. Treat the range as the answer.` Answer updated on its own and the wait check reran. I set it back to 72 and reran. | Yes. The warning explains the issue and the updated answer is visible. | `clear` | `08-wait-warning-1280.png`, `08-wait-warning-390.png` |
| 09 | Sample wait check | Looked at the check and downloaded its CSV. | `Sample wait check: 5 waits checked.` Rows: 72 (own wait, marked `aria-current="true"`), 96, 144, 240, 2000 hours; each has day-99 range and change. Help line explains the 0.05 µg/L shift. **Download table (CSV)** saved `pipememory_sample_wait_check.csv`. | Yes. The own-wait row is marked and the help line explains the numbers. | `clear` | `09-wait-check-1280.png`, `09-wait-check-390.png` |
| 10 | Limits panel | Opened **Limits** in the footer by keyboard, then closed it with Escape. | Heading `Limits`; sections **What the tool does**, **What it assumes**, **What it cannot tell you**, **When to look again**; buttons **CLOSE**, **PRINT LIMITS**, **COPY LIMITS**. Wording mentions fitting `sampled values`, `second and third samples are honest repeats`, and `fewer than 6 points`, which reads unlike the Field screen. | The panel opens and **CLOSE** is clear. The wording is generic and does not match the Field forecast, so a newcomer may hesitate. No dead end, so I did not change it. | `slow` | `10-limits-1280.png`, `10-limits-390.png` |
| 11 | Save case | Pressed **Save case**, entered `walk_lab_case` and the note `Walkthrough note: lab_walk.xlsx first run`, then saved. | Dialog: `Save case`, default name `pipememory-field-case.json`, note field, **Cancel**, **Save file**. Downloaded `walk_lab_case.json`. Toast: `Case saved: walk_lab_case.json`. Saved list on this device had 1 case. Focus returned to **Save case**. | Yes. Saving works and says the file name. But before the fix below, there was no header control to open the saved list to rename it. | `clear` | `11-save-case-1280.png`, `11-save-case-390.png` |
| 12 | Open case back from the header | Opened the saved `walk_lab_case.json` through header **Open case**. | Note above the answer: `Case opened: walk_lab_case.json. The forecast was rerun.` Forecast reran. Under the answer: `Last saved on 2026-12-23: 0.724–1.000 µg/L. This run is the same as the last saved one.` | Yes. It says the case opened and the forecast reran. | `clear` | `12-open-case-1280.png`, `12-open-case-390.png` |
| 13 | Saved cases list (Import cases panel) | Before the fix: tried **Import cases** (it opened the CSV file chooser), so I had to make an Export-all-cases CSV and import it to reach the saved list. After the fix: pressed the new **Saved cases** button. | Panel heading `Import cases`; inside: `SAVED CASES ON THIS DEVICE`, **OPEN CASE FILE**, search, **All cases**, case cards with **SAVE CASE FILE**, **EDIT NOTE**, **DELETE**. After the fix, with no saved cases it says `No saved cases on this device yet.` | Before the fix: **no way forward** without an export CSV. After the fix: **Saved cases** opens it directly. The panel title still says `Import cases`, but the list and **All cases** are visible. | `stuck` (fixed) | `13-import-cases-1280.png`, `13-import-cases-390.png`, `39-saved-cases-panel-1280.png`, `39-saved-cases-panel-390.png` |
| 14 | All cases table | Opened **All cases** from the saved cases panel. | `All cases`, `Showing 2 of 2 cases.` Table columns: Case name, Date saved, Rows, Detection limit, Wait check, Data check. Row buttons: name and **RENAME**. At 390 the table fits with no sideways page scroll. Empty state: `No saved cases yet.`, export and pack off. | Yes once the panel is open. The saved cases panel was the blocked step above. | `clear` | `14-all-cases-1280.png`, `14-all-cases-390.png` |
| 15 | Rename, edit state | Pressed **RENAME** on a row. | Input appeared in the row, filled with `walk_lab_case.json`, label `New case name`, buttons **SAVE NAME** and **CANCEL**. Focus was in the name input. | Yes. The input and save/cancel buttons say what to do. | `clear` | `15-rename-edit-1280.png`, `15-rename-edit-390.png` |
| 16 | Rename, saved | Typed `walk_lab_renamed` and pressed Enter. | Row name changed to `walk_lab_renamed`. Line: `Case renamed.` with **UNDO**. Focus returned to **RENAME**. | Yes. The new name, undo and next actions are clear. | `clear` | `16-rename-done-1280.png`, `16-rename-done-390.png` |
| 17 | Save case file | Pressed **SAVE CASE FILE** on the renamed card. | Downloaded `pipememory-case-walk_lab_renamed.json`. Message and live line: `Case file saved: pipememory-case-walk_lab_renamed.json.` Focus stayed on the button. | Yes. File name and result are named. | `clear` | `17-saved-case-file-1280.png`, `17-saved-case-file-390.png` |
| 18 | Open case file back | Chose the saved case file with **OPEN CASE FILE** in the saved list. | `Case file opened as walk_lab_renamed (2): a case with that name is already saved.` List count went up; the copy appeared as `walk_lab_renamed (2)`. Current result did not change. | Yes. It says what name was added and why. | `clear` | `18-open-case-file-1280.png`, `18-open-case-file-390.png` |
| 19 | All cases sort | Pressed the **Case name** heading by keyboard, then pressed it again. | Order changed A-to-Z, then reversed. Count stayed `Showing 2 of 2 cases.` | Yes. The rows reorder. | `clear` | `19-all-cases-sorted-1280.png`, `19-all-cases-sorted-390.png` |
| 20 | All cases filter | Typed `(2)`, then `no-such-case`, then cleared; ticked and unticked **Only cases that need more samples**. | `(2)` gave `Showing 1 of 2 cases.` No match gave `Showing 0 of 2 cases.` and `No case matches that.`; export and pack were off. The only-need tick kept 0 cases because the test cases said `Enough samples are in hand.` | Yes. Count, empty line and disabled buttons explain the state. | `clear` | `20-all-cases-filter-1280.png`, `20-all-cases-filter-390.png` |
| 21 | All cases tick boxes | Ticked cases with the row boxes and the select-all box. | Pack button changed to `SAVE REPORT PACK (2)` / `(3)`, with matching accessible name. | Yes. The ticked count appears on the button. | `clear` | `21-all-cases-ticked-1280.png`, `21-all-cases-ticked-390.png` |
| 22 | Report pack | Pressed **SAVE REPORT PACK (N)**. | Downloaded `pipememory-report-pack-2026-12-23.html`. Toast: `Report pack saved: pipememory-report-pack-2026-12-23.html`; live line also announced it. I checked the file: no `<script>`, no outside URL, cover page and one page for each ticked case. | Yes. File name and saved state are clear. | `clear` | `22-report-pack-1280.png`, `22-report-pack-390.png` |
| 23 | Report preview | Pressed header **Report**. | New tab: title `PIPEMEMORY lab report`, heading `Forecast and next test for benzene in a polyethylene pipe`, Field scenario, inputs, rows and the report text. Toast on the main page: `Print report opened`. No sideways scroll at 390. | Yes. It opens the print report with its own content. | `clear` | `23-report-preview-1280.png`, `23-report-preview-390.png` |
| 24 | Report file | Pressed **SAVE REPORT FILE** in **What this answer rests on**. | Downloaded `pipememory-report-walk-lab-case.html`. Toast and live line: `Report file saved: pipememory-report-walk-lab-case.html`. No fallback box. Checked the file: no `<script>` and no outside URL. | Yes. It names the file and confirms the save. | `clear` | `24-report-file-1280.png`, `24-report-file-390.png` |
| 25 | Data problems | Loaded `problems.csv` (row 2 value `not-a-number`). | Data check: `This file cannot be used.` and `Line 3: value 'not-a-number' is not a number, ND or <DL.` Data problems panel: `1 row needs a fix.`, columns Row, Time, Value, What is wrong; row 2, time 10, value `not-a-number`, `Value is not a number.` | Yes. It names the bad row, the value and the problem. The panel has **FIX THIS ROW** and **EXPORT PROBLEM ROWS**. | `clear` | `25-data-problems-1280.png`, `25-data-problems-390.png` |
| 26 | Data problems fix and export | Pressed **FIX THIS ROW**; then **EXPORT PROBLEM ROWS**. | Focus moved to the row's value input with `not-a-number`. Export saved `pipememory-problems-2026-12-23.csv`; toast `Problem rows exported: pipememory-problems-2026-12-23.csv`. | Yes. Focus lands on the cell to fix, and export says what it saved. | `clear` | `26-problem-fix-1280.png`, `26-problem-fix-390.png` |
| 27 | Help | Opened **Help** by keyboard. | `PIPEMEMORY quick guide`, buttons **Check this copy**, **What is new**, **Limits**, **SHOW YOUR FIRST RUN**, **Close**, **Try a sample case**, link to Using PipeMemory, and the guide. | Yes. Close is clear; the guide is readable. | `clear` | `27-help-1280.png`, `27-help-390.png` |
| 28 | Glossary links | Opened Help; checked **Words used here** and all 8 `?` links. | Nine terms: detection limit, budget, sample wait check, sigma, stagnation, forecast day, ensemble, case, data check. Every `?` link opened Help with focus on the matching term or word (`glossary-detection-limit`, `glossary-word-unit`, etc.). Escape returned focus to the header **Help** button, not to the `?` link that opened it. | The target is focused and visible. Returning to the header **Help** button instead of the `?` link adds a step for keyboard users, but it is not a dead end. | `slow` | `28-help-glossary-1280.png`, `28-help-glossary-390.png` |
| 29 | Display options | Toggled **LARGER TEXT** and **HIGH CONTRAST** with Space, then pressed **RESET DISPLAY**. | Both applied to the page and saved in local storage. Reset turned both off and announced `Display reset: larger text off, high contrast off.` No sideways scroll at either width. | Yes. Labels, checked state and reset result are clear. | `clear` | `29-display-options-1280.png`, `29-display-options-390.png` |
| 30 | First-run panel, all done | Reloaded the real `.xlsx` and ran it again. | `Your first run`, `4 of 4 done`, `Your first run is done.`, **HIDE THIS**. At 390 **HIDE STEPS** was also present and the steps stayed open. | Yes. The guide tells the user it is done and offers to hide. | `clear` | `30-first-run-done-1280.png`, `30-first-run-done-390.png` |
| 31 | First-run panel hidden | Pressed **HIDE THIS**. | Panel hidden. Live line: `Your first run hidden. Use Help to show it again.` Focus moved to **Load field data file**. | Yes. The live line says exactly how to show it again. | `clear` | `31-first-run-hidden-1280.png`, `31-first-run-hidden-390.png` |
| 32 | First-run panel shown from Help | Opened Help by keyboard and pressed **SHOW YOUR FIRST RUN**. | Help closed, panel returned, live line `Your first run shown.`, focus moved to the **Your first run** heading (`#first-run-h`). | Yes. Focus lands in the panel and the panel is visible. | `clear` | `32-first-run-shown-1280.png`, `32-first-run-shown-390.png` |
| 33 | Case note, edit | Pressed **EDIT NOTE** on a saved card. | Input `case-note-edit-input` opened with the old note, buttons **Save note** and **Cancel**. Focus was in the note input. | Yes. Input and save/cancel buttons are clear. | `clear` | `33-edit-note-edit-1280.png`, `33-edit-note-edit-390.png` |
| 34 | Case note, saved | Typed `Edited note: check the first flush` and pressed **Save note**. | Card showed `Edited note: check the first flush`; live line `Showing 3 of 3 cases`. Focus moved to the page body/list after save. | Yes, the note changed. A keyboard user loses their place after saving and must Tab back. No dead end, so I did not change it. | `slow` | `34-case-notes-1280.png`, `34-case-notes-390.png` |
| 35 | Delete confirmation | Pressed **DELETE** on a card. | Card asked `Delete this case?` with **YES, DELETE** and **CANCEL**. | Yes. Question and both choices are clear. | `clear` | `35-delete-confirm-1280.png`, `35-delete-confirm-390.png` |
| 36 | Delete with undo | Pressed **YES, DELETE**, then **UNDO**. | After delete: `Case deleted.` with **UNDO**; count dropped by one; live line `Case deleted.` After undo: card returned with its edited note; live line `Case restored.` | Yes. Undo is right beside the deleted line. | `clear` | `36-delete-undo-1280.png`, `36-delete-undo-390.png` |
| 37 | Compare line | Opened `walk_lab_case.json` from the header when a saved case with that name existed. | Under the answer: `Last saved on 2026-12-23: 0.724–1.000 µg/L. This run is the same as the last saved one.` (`#run-compare`). No line showed after a fresh load of the same `.xlsx` when the saved names did not match. | Yes. The line states the saved date, saved range and whether this run matches. | `clear` | `37-compare-line-1280.png`, `37-compare-line-390.png` |
| 39 | Saved cases panel after fix | Pressed the new **Saved cases** button at 1280 and 390; also opened it with 0 saved cases. | Opened the saved cases panel directly, without a CSV picker. With cases: `SAVED CASES ON THIS DEVICE (3)`, search, **All cases**, cards. With none: `No saved cases on this device yet.` Escape closed it and returned focus to **Saved cases**. Panel heading still says `Import cases`. | Yes. The content and **All cases** button are visible. The heading wording is stale from the old entry path, but it does not block the next step. | `slow` | `39-saved-cases-panel-1280.png`, `39-saved-cases-panel-390.png`, `41-saved-cases-empty-390.png` |
| 40 | Home header after fix | Reloaded with the fix at both widths. | Header now shows **Saved cases**; no sideways page scroll at 1280 or 390. | Yes. The button name says what it opens. | `clear` | `40-home-saved-cases-fix-1280.png`, `40-home-saved-cases-fix-390.png` |

Screenshots 01–37 were taken during the walk-through before the fix below, so their header does not show the new **Saved cases** button. Screenshots 39–42 were taken after the fix and show the new button and fixed panel. Screenshot 42 (`42-all-cases-empty-390.png`) shows the empty All cases state at 390.

## Stuck items and fixes

### Stuck 1: no header way to open saved cases or All cases after Save case

- **Where:** both widths, after **Save case** finished and before the fix.
- **What happened:** the header had **Import cases**, which opened only the CSV file picker. The saved cases list and its **All cases** button lived inside the `cases-import-dlg` panel, which only opened after importing an Export-all-cases CSV. I had to export the saved `.json` case file to CSV and import it just to reach the saved list. A first-time person with one saved case had no way forward to rename it, edit its note, delete it, save its case file or open **All cases**.
- **Old wording:** header buttons were `Save case`, `Compare`, `Report`, `Open case`, `Export all cases`, `Import cases`, `Run all saved cases`, `Export plan`. There was no `Saved cases` control. README and docs said: `Saved cases are listed in the Import cases panel: choose a CSV written by Export all cases to open it, then see Saved cases on this device.`; README also said `Open it from All cases in the Import cases panel.`
- **New wording / fix:** added one small header button:
  - Button label: `Saved cases`
  - Title: `See saved cases on this device: open, rename, note, delete or save a case file`
  - Attributes: `aria-haspopup="dialog"`, `aria-controls="cases-import-dlg"`
  - It opens the existing saved cases panel directly, without a CSV picker. **Import cases** still opens the CSV picker as before. Escape or Close returns focus to the button that opened the panel (**Saved cases** when opened there; **Import cases** after a CSV import).
  - Help now starts the All-cases help paragraph with: `Press Saved cases in the header to see saved cases on this device and open All cases.`
  - README now says: `Press Saved cases in the header, then All cases in that panel.` and `Press Saved cases in the header to open Saved cases on this device without a CSV file. The Import cases panel also shows the same list after you choose a CSV written by Export all cases.`
  - `docs/Using PipeMemory.md` now says: `Press Saved cases in the header to open the saved cases list without a CSV file. The Import cases panel also shows the same list after you choose a CSV written by Export all cases.` and `All cases (in the Saved cases panel) opens a table...`
- **No new panel, file format or setting.** The existing `cases-import-dlg` panel is reused. Version stays 0.2.
- **Test added:** `tests/test_first_run_walk_fixes.py::test_saved_cases_header_button_opens_panel_without_csv_and_returns_focus`. It checks the button markup and wiring, that it opens the panel without opening the CSV picker, that Escape returns focus to **Saved cases**, and that **Import cases** still opens the CSV picker and returns focus to **Import cases** after import.
- **Browser check after fix:** at 390 and 1280, **Saved cases** opened the panel with cases; with 0 saved cases it showed `No saved cases on this device yet.`; **All cases** opened the empty table and buttons stayed off; Escape returned focus to **Saved cases**; no sideways page scroll.

No other `stuck` items were found. The `slow` items above were left unchanged because each still has a clear way forward.

## Focus after each panel closes

| Panel | How it closed | Focus landed on |
|---|---|---|
| Limits | Escape or **CLOSE** | Footer **Limits** link (`#limits-link-footer`) |
| Help | **Close** or Escape | Header **Help** button (`#btn-help`) |
| Help opened from a `?` glossary link | Escape | Header **Help** button (`#btn-help`), not the `?` link |
| Help with **SHOW YOUR FIRST RUN** | Button press | **Your first run** heading (`#first-run-h`) |
| Save case | Escape or **Save file** | **Save case** button (`#btn-save-case`) |
| Compare | Escape | **Compare** button (`#btn-compare`) |
| Saved cases (opened from header button) | Escape | **Saved cases** button (`#btn-saved-cases`) |
| Saved cases (opened after CSV import) | Escape | **Import cases** button (`#btn-import-cases`) |
| All cases | Escape or **Close** | **All cases** button (`#btn-all-cases`) inside the saved cases panel |
| First-run **HIDE THIS** | Button press | **Load field data file** button (`#field-file-load`) |
| First-run **SHOW YOUR FIRST RUN** | Button press | **Your first run** heading (`#first-run-h`) |
| Report preview popup | Closing the popup | Main page stayed on **Report** (`#btn-report`) |
| Rename | Enter save | **RENAME** button in the row |
| Data problems **FIX THIS ROW** | Button press | That row's value input (`field-value-input`) |

Extra focus observations, not panel closes:

- After saving a case note, focus moved to the page body/list, not back to **EDIT NOTE**.
- After downloading the report file, focus moved to the page body.
- After saving a report pack, focus moved to the page body.
- After delete, focus moved to the saved list confirmation line; after undo, focus moved to the restored card/list area.

## Keyboard-only and screen-reader checks

- **Keyboard-only:** I reloaded and pressed Tab. The first stop was **Skip to main form**; Enter moved focus to chapter 2 (`#ch-2`). I used Tab, Enter and Space for mode tabs, first-run buttons, **Recompute**, wait input, Limits, Save case, Compare, Help, all glossary links, display toggles, rename, note edit, delete/undo, All cases sort/filter/select-all/export/report pack, and the new **Saved cases** button. Escape closed Limits, Help, Save case, Compare, Saved cases and All cases, with the focus results in the table above. The native operating-system file picker could not be driven by keyboard in the headless browser, so file inputs were supplied by the browser test bridge; the app's normal change handlers then ran.
- **Screen-reader check:** no system speech screen reader is installed in this VM (`orca`, `espeak` and `speech-dispatcher` were not found). I could not run spoken output. Instead I checked the Chromium accessibility tree and the live region on the same path. Verified names and roles:
  - Dialogs: `PIPEMEMORY quick guide`, `Limits`, `Save case`, `Compare two cases`.
  - Save case fields: textbox `File name` and textbox `Note (optional)`.
  - Compare status: status `Compare status`.
  - Buttons: **Saved cases** has the name `Saved cases`; **Import cases** still has `Import cases`; all visible buttons and links checked had names.
  - Live region `#live-status` announced the data check, run result, sample wait check, display reset, first-run hidden/shown, case renamed, case deleted, case restored, report pack saved and report file saved.
- **Gap:** no spoken screen-reader test was possible here. A real speech screen reader check is still needed if one is available.

## Test result

- Full suite: `564 passed, 2 xfailed, 1 warning in 235.09s`
- Doc-guard tests (`tests/test_offline.py tests/test_whats_new.py`): `14 passed, 1 warning in 3.62s`
- Focused checks after the fix: `19 passed, 1 warning in 11.25s`
- No new dependency and no outside request. Version stayed 0.2.
