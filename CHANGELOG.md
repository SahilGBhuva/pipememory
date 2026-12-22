# Changelog

Changes on `freebuff/real-data-safety-fixes` since `main`.
Lines in each topic run newest first. All five option switches stay off by default.
Forecasts and plans are simulated model output, not measurements.

## In-app change list

- Add a small **Display** section with **LARGER TEXT** and **HIGH CONTRAST** toggles, both off by default and remembered in local storage like the Result chart toggle, plus a **RESET DISPLAY** action: larger text makes page text about 25% bigger with tables scrolling inside their own box and no sideways scroll at 390 and 1280, high contrast raises text, line, border, focus outline and chart contrast while keeping the dashed forecast line and no colour-only meaning, both work with browser zoom and the operating system high contrast setting, and the toggles are screen only so the print report and saved report file keep today's layout; each toggle is a plain labelled checkbox reachable by Tab with its checked state read by a screen reader and one announcement on change; the Help **What is new** panel lists this entry; no new dependency, no outside request, and existing results, Data check, last run, Result chart, methods note, print report, Limits, saved cases, search, export, run all saved cases, sample wait check, data warnings and `/selfcheck` are unchanged.
- Add a **SAVE REPORT FILE** button beside **Print report** on a finished run: it downloads one self-contained HTML file named `pipememory-report-<case name or date>.html` with the same words and numbers as the print report (including the methods note, data warnings and settings), a plain inline SVG chart built from the same result numbers, a line at the top naming the data file and no uploaded data file, no outside links, no scripts and no images, no outside request; the file opens offline with dark text on white, a dashed forecast line and no colour-only meaning; if the browser blocks the download, the same content shows in a labelled read-only box with the text selected and the line `Copy the report from the box.`; the button is reachable by Tab and one announcement fires when the file is saved and one when the fallback box opens; the Help **What is new** panel lists this entry; no new dependency and existing results, Data check, last run, Result chart, methods note, print report, Limits, saved cases, search, export, run all saved cases, sample wait check, data warnings and `/selfcheck` are unchanged.
- Add a **Limits** panel: a `Limits` link in the footer and in the Help area opens a fixed-text panel in the page (not a new page and no outside request) with short headed sections **What the tool does**, **What it assumes**, **What it cannot tell you** and **When to look again**, a `PRINT LIMITS` button that prints only the limits text through the local report-style print path, and a `COPY LIMITS` button that copies the whole text as plain words with the same copy behaviour as the methods note (including a labelled read-only fallback box); the text is fixed words in the page, computes no number from a case and reads no case, so the same text shows with no result on screen; `Esc` and `CLOSE` close the panel and return focus to the link that opened it, focus is trapped while open, and one announcement fires on open and one on close; the Help **What is new** panel lists this entry; no new dependency, and existing results, Data check, last run, Result chart, methods note, print report, saved cases, search, export, run all saved cases, sample wait check, data warnings and `/selfcheck` are unchanged.
- Add a read-only **Data check** block when a Field data file is chosen: it shows the file name, number of rows read, first and last day, and a small table of the first 5 rows with the `day` and `value (µg/L)` columns under plain headings, plus one line `Data looks ready.` for a good file and a `CLEAR FILE` button that removes the chosen file and the block; a file that cannot be read or is missing a required column shows `This file cannot be used.` and one short line naming the missing column, while the existing run error messages stay as they are; choosing a file and checking it starts no run, changes no setting and leaves the result untouched, the file is read only once, and the block shows again with the same data after a refresh from the browser's last-run storage only when no finished result is shown; the table has a short caption naming the columns, the clear button is reachable by Tab, one announcement fires when the block appears and one when the file is cleared; the Help **What is new** panel lists this entry; no outside request, no new dependency, and existing results, last run restore, Result chart, methods note, print report, saved cases, search, export, run all saved cases, sample wait check, data warnings and `/selfcheck` are unchanged.
- Add **saved case search and notes**: a search box above the saved cases list filters as the worker types on the case name and note, shows `Showing x of y cases` with a `Clear` button, and shows `No case matches that.` when a search is empty; each saved case can carry a short one-line `Note (optional)` of up to 120 characters, shown under the case name, kept in the saved-case storage on this device, editable later from the list with an `EDIT NOTE` action, and written as a last `note` column in the saved cases CSV without changing the existing columns or their order; an active search makes **Run all saved cases** use the filtered list and say `Ran n of m` with the filtered count, while no search keeps the file picker and existing behavior; old saved cases without a note load fine and show no note, the search box and note field are labelled, updates make one announcement, Tab order stays top to bottom, the Help **What is new** panel lists this entry; no outside request, no new dependency, and existing results, last run restore, Result chart, methods note, print report, data warnings, sample wait check and `/selfcheck` are unchanged.
- Add a **Result chart** under the result numbers: a small dark-ink canvas picture, drawn in the page with no outside request and no new dependency, shows the measured results as small dots and the simulated forecast curve as a dashed line from the same numbers the results already show; the axes are labelled in plain words with the case's own time and value units, a short line under the chart names the forecast day and 90% range, and a `HIDE CHART` / `SHOW CHART` button above it remembers the choice in local storage and hides the chart by default on small pages; the chart is hidden in print and stays out of the print report, and the export, saved cases, run all saved cases, sample wait check, data warnings, methods note, last run restore and `/selfcheck` are unchanged; the chart has a short text label, the toggle is reachable by Tab, one announcement fires when the chart is drawn, and the Help **What is new** panel lists this entry.
- Keep the **last run** on screen after a close, refresh or reopen on the same machine: a finished run is saved in this browser's local storage with the settings, the data file name if one was chosen, the result numbers and the methods note (never the uploaded data file itself, and nothing is sent anywhere); on page load the stored run is shown like a finished run with a clear line at the top, `Showing your last run from this browser.`, and a `CLEAR LAST RUN` button that removes the stored run and the line and leaves the rest of the page as it is; only finished runs are stored, so a bad input, a validation error or a run in progress never overwrites the stored good run; if local storage is not available the tool works as before and says nothing, and damaged data or an unknown version is ignored with no error; one announcement fires when the last run is restored and the clear button is reachable by Tab; the Help **What is new** panel lists this entry; no outside request, no new dependency, and existing results, the export, saved cases, run all saved cases, the sample wait check, data warnings, the methods note, the print report and `/selfcheck` are unchanged.
- Add a **Methods note** section on a finished case: it builds one plain paragraph from the case as it ran, with the tool name and version, the data source and file name, the number of points, the sample wait, the forecast day, the options that were on, and the day forecast range with its unit; options that were off are left out, and the note makes no claim about water, health or safety; a **Copy note** button copies the paragraph as plain text and shows `COPIED` for a moment, or shows the text selected in a labelled read-only box when copy is not allowed; the same paragraph appears in the print report under the heading **Methods note** after the existing content, with no change to existing report words, tables or numbers; keyboard and screen reader: the button is reachable by Tab, the box is labelled, and one announcement fires when the note is built; the Help **What is new** panel lists this entry; no outside request, no change to `/selfcheck`, saved-case export, run all saved cases, the sample wait check, the data warnings or any existing result, and no new dependency.
- Add **Data warnings** when a field data file is loaded in Field scenario: the file name and a plain **Data warnings** list sit above the Field table, with a small count line such as "4 data warnings" and one screen-reader announcement; the checks are fewer than 6 measurement points, a gap of more than 60 days between neighbouring points, the same day listed twice, a value of zero or below zero, every value the same to the last digit, and a first sample day after the last sample day; each line says what was found and on which day or days; warnings never stop the run and never change the forecast, the plan, the report words or the print page, a loaded file with later days moves the Field forecast day to leave room after the data, and the Help **What is new** panel lists this entry; no outside request, no change to `/selfcheck`, saved-case export, run all saved cases or the sample wait check, and no new dependency.
- Add a **Sample wait check** section on a finished Field or Custom case: it reruns that same case at its own wait, then +24, +72 and +168 hours and the 2000-hour cap, and shows a small table with the sample wait, the day forecast range and the change from the case's own wait in the forecast unit; the case's own row is marked, one plain help line under the table explains the numbers and says plainly when a longer wait makes no real difference, a **Download table (CSV)** button saves the same rows as `pipememory_sample_wait_check.csv`, the table has a caption, real column headings and one run-end announcement, and the Help **What is new** panel lists this entry; no outside request, no change to the main forecast, existing report words, print layout, `/selfcheck`, saved-case export or run all saved cases, and no new dependency.
- Add **Run all saved cases**: choose saved `.json` case files and the app checks and reruns up to 20 of them with the normal calculation, one after another, then shows a table with the case name, day forecast range, test plan count, sample wait and PASS or a short reason for a case that cannot run; a line says when only the first 20 were run ("Ran 20 of N"), a **Download table (CSV)** button saves the same rows, the table has a caption and real column headings, the run end is announced once, and the Help **What is new** panel lists this entry; no outside request, no single-case calculation, `/selfcheck`, saved-case export or print-layout change, and no new dependency.
- Add **Import cases** beside **Export all cases**: it reads the CSV that Export all cases writes, checks every row with the same input limits as a typed case, adds each good row back to the saved-case list on this device with the same 19 columns, skips a bad row with a plain reason, skips a case with the same name and saved time as "already saved", fills a missing column with a safe default and names it, and shows one line such as "3 cases imported, 1 skipped" in a keyboard- and screen-reader-friendly panel; the Help **What is new** panel lists this entry; no outside request, no calculation, export or print change, and no new dependency.
- Add plain-English help on each part of the result: a small **What does this mean?** button on the day forecast range, the test plan count, the sample wait, the wall check line and the fit quality opens two or three simple sentences, closes with Escape and returns focus to the button; **How to read this** at the top of the result opens the first one, all help stays out of the print page, and the Help **What is new** panel lists this entry; no outside request, no calculation, saved-case, export or print-layout change, and no new dependency.
- Make the app usable from the keyboard and clear to a screen reader: add a **Skip to main form** link as the first Tab stop, real labels on every field, clear names on every button, result and sample groups with headings, one result line in the live region with the day forecast and plan count, Enter to run the Custom form, and Escape to close Help, What is new and Check this copy with focus back on the button that opened it; no outside request, no calculation, export, saved-case or print change, and no new dependency.
- Add **Try a sample case** on the Custom start state and in the Help panel with **Check this copy** and **What is new**: it fills the form with a built-in sample case, runs the normal analysis with no outside request, shows one `SAMPLE CASE` note with a Reset button, keeps the sample out of saved cases and the export unless you press **Save case**, and passes the same input rules as any other case.
- Add **Check this copy** in the **Help** header beside **What is new**: a plain panel runs the four fixed cases one after another inside the app with no outside request, shows one row per case with PASS or FAIL and a summary line such as "4 of 4 passed", puts focus on the panel and back on the button, and announces the summary once in the screen-reader live region.
- Add a small **What is new** button in the **Help** header: a plain panel shows the top section of this local `CHANGELOG.md` (no outside request), closes with **Close** or Escape, puts focus on the panel and back on the button, and announces once in the screen-reader live region; a missing or empty changelog shows "No change list in this copy."

## Docs

- Point living docs to `CHANGELOG.md` for test counts, remove fixed counts and stale ZIP or build numbers, and add a small test that fails on four-digit test counts or 40-character SHAs in touched docs.

## Saved setup

- Keep the last valid Custom pipe setup in local storage (pipe size, sample days without results or detection limits, budget, forecast day, wait and option switches); fill the form with it on return, show "Form filled from your last setup" with a "Start fresh" button, and skip saves while a setup field is invalid or a case is open.

## History filter

- Add a search box above the chapter 3 competing-histories list that filters rows by name and shown values, with a count line, a one-line no-match message, a Clear button, and arrow-key movement through visible rows.

## Screen reader announcements

- Add one hidden live status region for screen readers: it announces run start, a short run result, load or field refusal reasons, and opened case names, without per-keystroke or duplicate lines.

## Safety fixes for real data

- Add a fast forecast path and keep the old slow path behind a footer switch; the two paths match inside 0.1% at every tested wait.
- Let Custom and Field use a sample wait from 1 to 2000 whole hours (default 72); waits above 168 hours show a short warning and a one-click **Use a larger history ensemble** button.
- Add a 50-seed long-wait study: the low seed-0 middle at long waits is one random draw, not a physics bias, and the larger ensemble gives a steadier middle.
- Add an independent finite-difference check from 24 to 2000 hours, with tests for thin-wall, thick-wall, short-exposure and long-stagnation cases.
- Show **What this answer rests on** in step 3 and the export: the forecast, options used or blocked, the two most important warnings, and a one-switch-at-a-time comparison.
- Update README, the what-to-turn-on guide, the refused and warned input table, the results index and the limitation register to match the checks and warnings.
- Show a `MODEL LIMIT` line in every run and export: no switch adds batch exposure or a sealed outer pipe wall.
- Warn plainly when an option cannot be used and fall back to the default run: `WALL OPTION NOT USED`, `NOISE OPTION NOT USED` and `LARGER ENSEMBLE OPTION NOT USED`.
- Give a `RAMP OPTION LIMIT` warning on falling or flat results with idle gaps; the four-case ramp run still runs.
- Block flow answers when every test starts as the last one ends, with no idle gap; the flow switch stays on, but the run uses and shows the stagnant answer with `STAGNANT SOAK PROTOCOL: FLOW ANSWER BLOCKED`.
- Refuse bad Custom inputs before a run with plain reasons: pipe size, row order, overlap, stand time, sample wait, result and detection-limit limits, empty or unsampled table, tests after the forecast day, lab budget and forecast day.
- Warn and still run for fewer than 3 detected results, results below the detection limit, all non-detects, large results, budget 0 and units changes; show `NO ROOM FOR NEW TESTS` and `LONG HORIZON` warnings too.
- Limit the uncertain-wall option to 0.8 to 1.25 times the entered wall, and show three quick forecasts with the wall fixed at 0.8×, entered and 1.25× with their spread in step 3 and the export.
- Check `MODEL MISMATCH` at the starting lab-noise level (0.15) when the lab-noise option is on, so a higher noise estimate cannot clear the warning; noise and mismatch are separate warnings.
- Estimate the lab-noise level by comparing each result with a fit that leaves that result out (leave-one-out residuals), never lower it, need 3 detected results, and use the same level for the plan when the option is on.
- Add five Custom option switches, all off by default: uncertain wall thickness, lab-noise estimate, larger history ensemble (900×270), possible flow between tests, and rising flow ramp. The ramp switch replaces the flow switch when both are on.
- Add two model test options that are not checkboxes in the app: continuous wall thickness and a lab-error curve that allows more large misses; defaults are unchanged.
- Add study reports and scripts for the five options, the seven-case matrix, real-lab checks on EPA Fig2b and Huang 2018, bias, sensitivity and all-five misses; simulated numbers are marked [SYN] and real-lab numbers [REAL-LAB].

## Case files

- Show one line naming both builds and the biggest difference only when a reopened number differs by more than 0.1%.
- Refresh the saved example `results/lab-a-to-lab-b-custom-case.json` for this build.
- Open case restores the inputs and options and reruns the forecast; matching forecast numbers, chance of going over the threshold and plan rows open with no build line.
- Refuse a damaged or out-of-range case file with the bad field and allowed range before the page changes, with no build line.
- Add **Save case** and **Open case** in the header; Save writes one plain-text `.json` file with the scenario, inputs, options, results, version and build ID.

## Report and compare

- Add **Compare** beside **Save case**: choose two saved case files and open a one-page side-by-side page with differing inputs marked, the top difference line, full warnings, per-file refusals and both builds in the footer.
- For an EPA case with no chance of going over the threshold, Compare and Report say `Not provided in this result.` and give the reason.
- Add **Report** beside **Save case** and **Print report** in step 3; both open a clean black-on-white report page and ask the browser to print it.
- Report lists the scenario and inputs, all five forecast numbers (quantiles), chance of going over the threshold, detection limit, full sample plan, **What this answer rests on**, every warning, model limits and a footer with version, build ID and date, using plain option names.
- Report works in EPA, Field and Custom modes and for an opened case; the footer names the build that made the file and the build that reran and printed it, plus any difference line.

## Self check

- Show the short build ID in the footer from the environment, git, or the ZIP `.git_archival.txt` file; show `unknown` if none is found.
- Add **Check this copy** in the header; it opens `/selfcheck` in a new tab and leaves your data and the page address alone.
- Run four fixed cases (EPA Fig2b, Custom example, and plain finite-difference cases at 72 and 336 hours); each line shows answer, stored reference, expected range, PASS or FAIL, and gap in percent.
- Use a 5% expected range around the two worked examples and 1% around the two finite-difference cases, and show `This copy may be broken.` with what to send back when a case fails.

## Offline use

- Point ZIP size and SHA-256 to the download page instead of quoting old values in the docs; keep the clean unzipped-copy check in the install note.
- Keep the commit ID inside the downloaded ZIP via `.git_archival.txt` so an extracted copy without `.git` shows its build.
- Store fonts, Three.js and D3 locally under `web` with full license files, and add offline tests that check no page uses an outside file URL.
- Add a no-terminal lab kit with Start files for Windows, macOS and Linux, a local Python launcher, ports 8000 then 8010 and up when busy, and an install note.
- Show the real port in the busy-port message so the address in the black window matches the port in use.

## Phone layout

- Fit all header controls and mode tabs inside 390 px and laptop widths; a slightly tighter header at 1241–1440 px makes room for Help.
- Make Report and Compare fit phone screens, and fit the Help panel at 1280 and 390 px with pictures in 2 columns on wide screens and 1 column on phone, with no sideways scroll.
- Fit the Custom table, evidence key and chart labels at narrow and desktop widths, and stop the header clipping Export plan at 761–1440 px.
- Pause and hide the off-screen 3D pipe picture so scrolling and Open case do not stall on narrow screens.

## Keyboard access

- Show a visible 2 px teal focus outline on links, buttons, summaries, text areas and tabbable items; table inputs use a 1 px outline.
- Hide closed guided-demo controls from Tab and keep Tab inside the welcome panel while it is open.
- Make history rows and mode tabs usable from the keyboard: Enter or Space selects a history, and arrow keys switch mode.
- Move focus to the next useful control after add row, remove row, clear table, sample checkbox or unit change; focus the confirmation box when needed.
- Press Enter in a Custom number or text field to run the analysis when it is ready, or to show the reason it cannot run.

## Help

- Add a **Help** link in the header next to **Check this copy**, with a visible 2 px teal focus ring; Enter opens Help, Close or Escape closes it, and focus returns to the link.
- Open an in-app Help panel with the 10-step quick guide text and its local pictures; it works offline and uses no outside URL.
- Shorten Custom option labels into expandable details, clarify headings and case notes for the first-time walk, and add `docs/QUICK-GUIDE.md` with its pictures.

## Tab-switch fix

- Make scenario tab clicks last-click-wins: give each tab click, refresh, custom run, history pick, reveal and case open a new tag, and ignore late answers from earlier actions before they change the page or throw an error.

## Checks

- 434 tests pass (2 expected failures, 1 warning), `node --check` passes for all JS files in `web/js`, `/selfcheck` passes all 4 cases, and the browser walk passes at 1280 and 390 px.
