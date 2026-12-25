# Using PipeMemory

After a finished Field run, `HOW SOLID IS THIS RANGE?` repeats the file three times with one setting changed and shows the forecast ranges at day 300 in µg/L. A saved case keeps the table and shows it again on open with `Range check on <date>.`

Without a terminal, double-click `START PipeMemory.command` on Mac or `START PipeMemory.bat` on Windows at the top of the project. The file checks for Python 3, makes `.venv`, installs the packages, starts the server, opens the browser, and prints `PipeMemory is running. Close this window to stop it.`

PIPEMEMORY is decision support for benzene in polyethylene water service lines after a wildfire.
It fits possible contamination histories to lab results from one service line, gives a simulated 90% range for the first-draw benzene on a chosen day, and ranks the next stagnation tests by how much each is expected to narrow that forecast.
All forecasts, histories and plans are simulated model output, not measurements. The tool does not certify water as safe.
This page covers the Field workflow, limits and units, cases and reports, display options and what the tool cannot do. For the longer example walkthrough and the model notes, see the [README](../README.md).

## First run and example data

The app opens in **EPA lab evidence** mode. Choose **Field scenario** for the Field workflow.

**Your first run** sits above the Field table. It has four steps:

| Step | Button | What the button does |
|---|---|---|
| 1. Load a data file | **LOAD A FILE** | Moves focus to **Load field data file**. **TRY AN EXAMPLE** sits first and loads the built-in teaching file. **MAKE A SHEET FROM THE EXAMPLE** saves `pipememory-example.xlsx` (sheet `Example data`) with the same 40 made-up rows for practice. |
| 2. Check the data | **CHECK THE DATA** | Moves focus to **Data check**. |
| 3. Set the detection limit | **SET THE LIMIT** | Moves focus to the first **DL** box, or the **Unit** select for a long read-only record. |
| 4. Run the check | **RUN THE CHECK** | Moves focus to **Recompute**. |

The four buttons only move focus. They never tick a step and never start a run.
Each step ticks from real state: a loaded file with rows, a passing Data check, valid positive limits in range, and a finished run that is not pending or stale.
A count line shows `N of 4 done`. After you choose **Field scenario** it starts at `1 of 4 done`, because only the valid default detection limit is done. The first automatic preview run does not tick step 4; press **Recompute** or change a Field control to finish a run. When all four are done the panel says `Your first run is done.` and shows **HIDE THIS**.
**HIDE THIS** stores the hide choice in local storage under `pm-first-run`. **RESET DISPLAY**, larger text and high contrast do not change it.
**SHOW YOUR FIRST RUN** in **Help** closes Help and shows the panel again, switching to Field scenario first if needed. A user with saved cases sees the panel hidden at first.
At 390 px the panel collapses to **SHOW STEPS** and **HIDE STEPS**.

**TRY AN EXAMPLE** loads `Example data (40 made-up rows)` from a local module. The rows are made up for teaching, not field data.
The fixed setup is: geometry `HDPE A 3/4in`, budget 3, objective `qoi_var`, threshold 5 µg/L, sample wait 72 hours, limit unit µg/L, flush log unconfirmed, and forecast day 300.
A notice above the Field table says exactly `This is example data. It is not your own data.` and sits beside **LOAD YOUR OWN FILE**.
While the example or its result is in use, **Save case** and **SAVE REPORT PACK** stay off and give a screen-reader reason. CSV export and the wait-check CSV still work.
The example gives the same answer every time. **Recompute** shows day-300 forecast `0.027–0.288 µg/L` (90% interval, simulated) and next test `flush on day 294, 3 d stagnation`.
The methods note, print report and saved report file say `Example data`. Loading a real file replaces it; reload starts again with the usual default row.

## Run speed

A normal forecast takes about 1 second (0.7 to 1.1 seconds), and a repeated warm forecast takes 0.03 to 0.8 seconds. A 5,000-row Field run takes about 2.7–3.0 seconds direct, down from 7.9–9.7 seconds before the speed fix. A 20,000-row Field run takes about 9–10 seconds direct on this machine (target: about 12 s or less). A 5,000-row sample wait check takes about 1.6–2.0 seconds direct. The browser check measured 2.7–6.1 seconds for the 5,000-row Field run at 1280 px, under the 8 s target on that machine.
When a run or a wait check takes more than 1 second, a working line counts real seconds (`Working. 3 s.`) with a **CANCEL** button. **CANCEL** stops that run, hides the working line and leaves the old result, chart, methods note and last run as they were.
Set `PIPEMEMORY_DEBUG_TIMING=1` (or `true`, `yes`, `on`) before starting the server to add one result line: `Stage times (s): data check ...; fit ...; forecasts ...; strategies ...; chart data ...; writing the answer ...; total ...`. It is off by default.

## Field table

Chapter 02 holds the table. Each row means: flush on that day, let the water stand for the stagnation time, then take the first draw.

| Column | What it shows |
|---|---|
| **flush day** | The day of the flush, from 0 to 365. Day 0 is the first flush after contaminated water stopped entering the line. |
| **stagnation** | How long the water stood before the flush: 8 h, 1 d, 2 d or 3 d. |
| **sampled** | Ticked when the water was sent to the lab. Unticked rows are flush-only rows that still count in the history. |
| **µg/L** | The lab result in µg/L. A blank cell or `ND` is a non-detect, treated as censored below the detection limit, not as zero. |
| **DL** | The detection limit for that row, shown in the chosen unit (`µg/L` or `mg/L`). |
| **source** | `simulated` for the default synthetic rows, `user` for rows you type or load, and `example` for the teaching rows. |

Every flush since day 0 must be entered, including flushes that were not sampled. An omitted flush changes the wall inventory and can hide a model mismatch.
Tick **Every flush since day 0 is entered above, including flushes that were not sampled** before a real run. Until you do, the app shows `Flush log not confirmed: forecasts are provisional.`
**+ Add measurement** adds a row. **Reset to simulated defaults** restores the synthetic start.
On an editable row, click the value or press Enter to open the value box. Enter or Tab saves the value and Escape cancels. Clicking the flush day explains that the time cell is read-only.
Saving a value edit shows `Row changed.` and adding a row shows `Row added.`, each with **UNDO** for 10 seconds. Changing the data clears the old result until you press **Recompute**.
Files with more than 200 rows show every row read-only. The line says `Long record: all N rows are shown read-only so the page stays quick. Press Recompute to run all rows.`

### Loading a Field file

**Load field data file** accepts CSV, TXT or Excel `.xlsx` (load button or drop a file on the Field file bar). The required columns are a day column (`day`, `sample_day`, `sample_day_days`, `flush_day`, `t_start_days`, `t_start`) and a value column in µg/L (`value`, `result`, `measured_value`, `benzene_ug_l`, `value_ug_l`, `value_ug_per_l`). CSV and TXT may use a comma or a point as the decimal mark, `;` or a tab as the separator, a leading byte-order mark, and dates in ISO, day-first, dotted or `4 Mar 2019` form. Unclear dates stop with `This file has dates that could be day first or month first. Tell us which one, then try again.` and the first three such rows; choose `Dates are day first` or `Dates are month first` next to the file picker to continue. A read line such as `Read 2 rows. Decimal comma.` is shown. Results include a plain `WHAT THIS MEANS` paragraph in ordinary words. `SAVE A BACKUP` and `RESTORE FROM A BACKUP` move every saved case, run and range check to a new computer. **RUN MANY FILES** beside **Load field data file** runs up to 20 files at once with the settings on screen and shows one table with a CSV export.
Optional columns are `stagnation_hours` (default 72) and `detection_limit` (default 0.5 µg/L). `#` comment lines are ignored.
For `.xlsx`, the tool uses the Python standard library only (`zipfile` and `xml.etree`), reads the first sheet only, takes its first row as the header row, accepts the same header names as CSV, and shows which sheet was read.
A bad `.xlsx` gets one plain line saying what to do: a file that is not a real `.xlsx`, a sheet with no rows, a header without a day or value column, or a formula or text in a numeric column.
A Field file can be up to 900 kB and the tool reads the first 20,000 rows. A longer file or sheet is still accepted and shows `This file is long. The tool reads the first 20,000 rows.`

**Data check** is a read-only block above the table. It shows the file name, `Rows read: N · First day: X · Last day: Y`, the read time (`Read N rows in X s.`), and `Data looks ready.` or `This file cannot be used.` with the reason. For an `.xlsx` file it also shows `Sheet read: <sheet name>`. A table shows the first 5 rows under `day` and `value (µg/L)`. **ADD A ROW** and **CLEAR FILE** sit in the Data check header for accepted files.

**Data warnings** is a separate plain list with a count line such as `4 data warnings`. It checks:

- fewer than 6 measurement points;
- a gap of more than 60 days between neighbouring points;
- a day listed twice;
- a value of zero or below zero (a negative value runs as 0 µg/L);
- every value the same;
- a first sample day after the last sample day.

Warnings never stop a run. They do not change the forecast numbers or the report.

**Data problems** opens under the Field table when a chosen file has rows that cannot be used. The table has four columns: **Row**, **Time**, **Value**, **What is wrong**. The problem words are:

- `Empty cell.`
- `Time is not a number.`
- `Value is not a number.`
- `Negative value.`
- `Time is not later than the one above.`
- `File is too short to use.`

The count line says `1 row needs a fix.` or `N rows need a fix.`
For files with 200 rows or fewer, each problem row has **FIX THIS ROW**, which moves focus to that row's value box in the Field table. For long files the panel shows `Long files are read-only. To fix a value, use a smaller file.` and no fix button.
The panel lists at most 200 problem rows. Above that it says `Showing the first 200 of N problem rows.`
**EXPORT PROBLEM ROWS** downloads `pipememory-problems-<date>.csv` with the same four columns and every problem row, including rows beyond the first 200.
Data problems never block a run. A clean valid file closes the panel.

## Limits and units

| Input | Accepted range and default |
|---|---|
| Inner radius | 0.3–3.0 cm (measured EPA lab pipes are 0.4–0.9 cm). |
| Wall thickness | 0.1–1.0 cm. The uncertain-wall option varies 0.8–1.25 times this value. |
| Forecast day | Whole day from 1 to 365. Default: 57. |
| Sample wait | Whole hours from 1 to 2000. Default: 72. Waits above 168 hours warn and offer **Use a larger history ensemble**. |
| Lab budget | Whole number from 0 to 10 additional tests. Default: 3. |
| Custom rows | At most 40 rows and 50 kB; at least one row must be sampled; every sample must finish by the forecast day. |
| Field rows | The tool reads the first 20,000 rows from a CSV, TXT or first `.xlsx` sheet up to 900 kB; all read rows are used by **Recompute**. |
| Detection limit | `1e-6` to `1.79e6 µg/L` (equivalently `1e-9` to `1790 mg/L`). |
| Result | A number from 0 to `1.79e6 µg/L`, `ND`, or `<DL`. |
| Flow / wait limits | Stagnation per row must be more than 0 and at most 720 hours in Custom CSV. Field rows use 8 h, 1 d, 2 d or 3 d. |

### Detection limit unit in Field

The **Detection limits** panel above the Field table shows the current limit in the picked unit, for example `0.05 mg/L on all 7 rows` or `0.05 mg/L (row 1); 0.1 mg/L (rows 2, 3, 4)`. If the file has a detection-limit column (`detection limit`, `detection_limit`, `dl`, `reporting limit` or `reporting_limit`), each row uses its own limit; a blank or 0 row uses the field limit and shows `Row n: no detection limit. Using the field limit.` in Data problems, and the panel says `This file has its own detection limits.` with the range, for example `1 to 10 µg/L`. A file without that column uses the single field limit, and answers stay the same when every row carries the same limit as the field value.
The labelled **Unit** select has `µg/L` (default) and `mg/L`. The note says once: `Data is in µg/L. The limit can be entered in mg/L.` A Field file's values can be in µg/L or mg/L: pick the **Data unit** select before loading and mg/L values are multiplied by 1000 and shown as µg/L.

Data values, the chart axis, Data check, Data warnings, the report result column and the model stay in µg/L. Data values are never converted.
When `mg/L` is picked, the page converts the limit to µg/L at `1 mg/L = 1000 µg/L` before the run. The model always works in µg/L.
A bad limit keeps the old value. An empty, zero, negative or non-numeric value says `Row N: the detection limit must be a positive number (for example 0.5).` A value outside the range says `Row N: the detection limit must be between ... µg/L.` or `... mg/L. Check the units.`
The picked unit is shown with every limit: in the limit field, the panel, the methods note, the print report, the saved report file and the saved case (`inputs.limit_unit`). Old cases without it default to `ug/L`.
In Custom investigation, the **Units** selector above the table sets `µg/L (ppb)` or `mg/L (ppm)` for every row and detection limit. It does not convert the numbers; changing it warns and asks you to confirm the sampling history again.

## Sample wait check

After a Field or Custom run finishes, the **Sample wait check** section below step 3 reruns that same case at:

- its own wait;
- +24 hours;
- +72 hours;
- +168 hours;
- the 2000-hour cap.

Every wait stops at 2000 hours. The section shows a small table with headings **Sample wait (hours)**, **Day forecast range** and **Change from own wait (low / high)**. The row for the case's own wait is marked `aria-current="true"`.
The help line says the change column shows how far the low and high ends move from the case's own wait, in µg/L. A shift under 0.05 µg/L at both ends makes no real difference to these numbers.
**Download table (CSV)** saves `pipememory_sample_wait_check.csv` with the same rows and columns.

The check does not change the main forecast, the plan, the report or the saved case.
For a long Field record the check uses the first 20,000 rows and says `Sample wait check: 20,000 rows used.` or `Sample wait check: the first 20,000 rows used; the file has 20,001 rows.`
The working line appears after 1 second with **CANCEL**. **CANCEL** stops that check and leaves the last good wait answer in place.
EPA lab evidence has no Sample wait check section.

## Cases, case files and saved cases

**Save case** in the header asks for a file name and an optional note (up to 120 characters). It downloads one plain-text `.json` file and adds the case to **Saved cases on this device** in local storage. The case holds the scenario, inputs, options, results, version, build and note. It is plain text, with no outside request.
**Open case** in the header picks a saved case file, restores the inputs and options, and reruns the forecast. A matching rerun opens with no build line when every quantile, `p_exceed` and every plan row match inside 0.1%. If a saved number differs by more than 0.1%, one line names both builds and the largest difference. A damaged or out-of-range file is refused before the page changes, with the bad field and allowed range, and shows no build line.

Press **Saved cases** in the header to open the **Saved cases** panel without a CSV file. The **Import cases** button in the header picks a CSV file written by **Export all cases**; after the import, the same **Saved cases** panel lists the cases.
There you can:

- search by case name or note, with a **Clear** button;
- edit a note on a card; saving it returns focus to the saved note;
- delete a card with **Delete this case?**, **YES, DELETE** and **CANCEL**, then **UNDO**;
- **SAVE CASE FILE** to download `pipememory-case-<case name or date>.json`;
- **OPEN CASE FILE** to add a `.json` case file to the saved list without changing the current result;
- open **All cases**.

Opening a case file with a name already in the list does not overwrite the old case. The new card gets the next free name, for example `<name> (2)`, and the panel says so.
A saved CSV summary row with no stored case rows refuses with `This saved case has no rows or settings.` A file that is not a PipeMemory case file says `This is not a PipeMemory case file.`

When a run finishes and a saved case with the same name is in the saved list, one plain line sits under the answer: `Last saved on <date>: <range> µg/L. This run is higher, lower, wider or narrower by <amount>.` It compares the shown 90% range, using the same low and high figures and unit as the answer, with the latest saved run of that case. Equal shown ranges say `This run is the same as the last saved one.`, and with no same-name saved case or with example data no line shows. The line is screen only and does not change CSV export, the report pack or the print report.

**Run all saved cases** in the header checks and reruns up to 20 saved `.json` files with the normal calculation, one after another, and shows one row per case: case name, day forecast range, test plan count, sample wait and result.
**Import cases** in the header picks the CSV written by **Export all cases** and adds valid rows to the saved list in the **Saved cases** panel; invalid rows are skipped with the reason.

## All cases table

**All cases** (in the **Saved cases** panel) opens a table of every saved case on this device, newest first, one row per case. The columns are:

| Column | What it shows |
|---|---|
| **Case name** | The saved case name, or `-`. |
| **Date saved** | The saved date (`YYYY-MM-DD`), or `-`. |
| **Rows** | The saved row count, or `-`. |
| **Detection limit** | The saved limit and unit as stored, for example `0.5 ug/L`, or `-`. Sorting compares limits in µg/L while the cell shows the saved unit. |
| **Wait check** | `Enough samples are in hand.`, `1 more sample is needed.`, `N more samples are needed.`, `The data cannot say yet.`, or `-`. |
| **Data check** | `Pass`, `Warning`, or `-`. |

Every column heading is a sort button. The first press sorts ascending (A to Z, oldest to newest, or smallest to largest); a second press flips the direction. A visible arrow and `aria-sort` mark the active column, and the screen reader name gives the direction, for example `Case name, sorted A to Z`. Missing `-` values stay at the bottom in both directions.

Above the table, a **Filter by case name** box keeps names containing the typed text, ignoring case. The **Only cases that need more samples** tick box keeps cases whose Wait check says 1 or more samples are needed. Both filters work together and keep the current sort.
The count line reads `Showing X of Y cases.` and adds hidden ticks, for example `Showing 6 of 20 cases. 8 ticked.`
With no saved cases it says `No saved cases yet.` When a filter keeps nothing it says `No case matches that.` and keeps the export and pack buttons off.

Click a row or the case name button to open that case and rerun it.

Each row has a **RENAME** button. It opens one field filled with the current name, with **SAVE NAME** and **CANCEL**; Enter saves and Escape cancels. A blank name says `A case needs a name.`; a name already used by another saved case says `That name is already used.` Spaces at both ends are trimmed. A case name can have at most 240 characters and no control characters. A rename changes only the name and keeps the data, the note, the saved result and the date. It shows `Case renamed.` with **UNDO** for 10 s. The list order and any sort or filter stay as they are after a rename; the renamed case stays where it was until the list is sorted again.
**EXPORT ALL CASES** saves `pipememory-all-cases-<date>.csv` with the same six columns plus the full **Note**, using the rows as shown, in their sorted and filtered order. The CSV and the report pack show the new name after a rename.

## Report pack

**SAVE REPORT PACK (N)** saves `pipememory-report-pack-<date>.html` for the ticked shown cases only, in shown order. The number `N` counts shown ticks. The file has:

- a cover page with the date, the number of cases and a table of the ticked cases;
- one page per ticked case with that case's single report text, word for word;
- no script and no outside request.

An unreadable case gets a page saying `This case could not be read.`
**SAVE REPORT PACK** is disabled when no shown case is ticked and while example data is loaded.

## Report, report file, methods note and Limits

The **Report** button in the header and **Print report** in step 3 open one black-on-white report and ask the browser to print it. It lists the scenario and inputs, all five forecast numbers, `p_exceed` and its threshold, the detection limit, the recommended sample plan in plain words, **What this answer rests on**, every warning, the model limits, and a footer with the app version, build ID and date.
An opened case prints the same report and adds the build that made the case file and the build that reran it, plus any saved-to-reopened difference line.
**SAVE REPORT FILE** beside **Print report** downloads the same report as one self-contained HTML file named `pipememory-report-<case name or date>.html`. It has no script and no outside request.

**Methods note** sits below step 3 on a finished EPA, Field or Custom run. It builds one plain paragraph from the case as it ran. It starts with `PIPEMEMORY version 0.3.` and gives the data source and file name (if any), number of points, Field file check rows and read time, rows used by the sample wait check, sample wait, Field detection limit (including the picked unit when mg/L), forecast day, options on or blocked, warnings that matter most, and the simulated forecast range. It makes no claim about water, health or safety. **Copy note** copies the paragraph and changes to **COPIED**. If the browser blocks copy, a read-only box holds the text selected. The same paragraph appears under **Methods note** in the print report and saved report file.

The **Limits** link in the footer and Help opens a fixed-text panel with short sections: **What the tool does**, **What it assumes**, **What it cannot tell you** and **When to look again**. It uses the Field words: day forecast range, sample wait, detection limit and µg/L. It reads no case and makes no outside request. Its printable version is at `/api/limits/print`.

## Data check, warnings and problems at a glance

| Where | What it is | Stops a run? |
|---|---|---|
| **Data check** | Read-only preview of a chosen Field file: rows read, first and last day, read time, pass or fail reason, and the first 5 rows. | A file that cannot be used shows its reason and leaves the current case in place. |
| **Data warnings** | Plain list of likely data issues in a chosen Field file: sparse points, long gap, duplicate day, zero or negative value, all values equal, first day after last day. | Never. |
| **Data problems** | Row-by-row list of cells that cannot be used, with **FIX THIS ROW** and **EXPORT PROBLEM ROWS**. | Never. |

## Display options

At the top of chapter 01, **Display** has two labelled checkboxes and a reset button:

- **LARGER TEXT** sets a screen text scale of 1.25, about 25% larger text across numbers, labels, lists, tables, panels and buttons.
- **HIGH CONTRAST** uses a white background, black ink, dark accents and dark borders, makes focus outlines solid 3 px, and switches the pipe stage to a black background.
- **RESET DISPLAY** turns both back off and announces `Display reset: larger text off, high contrast off.`

Both toggles are off by default and remembered on this device under `pm-display`.

**Wider range for days far from the last measurement** is off by default. When it is on, the forecast range grows with the distance from the last measurement, because the normal range missed real points on held-out data. Missing, blocked or damaged storage falls back to off silently.
The options are screen only. The print report, saved report file, report pack, methods note and results keep their usual layout and numbers. Display controls are hidden in print. **RESET DISPLAY** does not change **Your first run** or the Result chart toggle.

## Help, glossary and `?` links

**Help** in the header opens **PIPEMEMORY quick guide**. It has the 10-step Custom investigation walkthrough and four local pictures.
The Help header has **Check this copy**, **What is new**, **Limits**, **SHOW YOUR FIRST RUN** and **Close**. The body has **Try a sample case**, a link to this page, and the **Words used here** glossary.
The glossary has nine terms: detection limit, budget, sample wait check, sigma, stagnation, forecast day, ensemble, case and data check.
The `?` links beside the Field table labels (`flush day`, `stagnation`, `sampled`, `µg/L`, `DL`, `source`) and beside **Detection limits** and **Unit** open Help at the matching glossary word. Each link has the screen-reader name `What is <term>?`. Closing Help from a `?` link returns focus to that `?` link; closing it from **Help** returns focus to **Help**. Every panel returns focus to the control that opened it.
**What is new** shows the first section of the local `CHANGELOG.md`. **Check this copy** opens `/selfcheck` in a new tab and runs four fixed reference cases.
Help, its pictures and this guide work offline with no outside request.

## What the tool cannot do

- **It does not certify water as safe.** It does not recommend lifting advisories or replace required regulatory sampling. A non-detect is not proof of absence.
- **Scope is benzene in polyethylene only.** The model covers HDPE and PEX-b. PEX-a was not tested by EPA. It does not cover copper, PVC or other contaminants.
- **The physics is stagnant lab pipe.** It was validated on stagnant pipe at 19–22 °C, not on flowing, heated or fire-damaged pipe. Flow switches are opt-in and experimental.
- **Your pipe parameters are priors.** Wall diffusivity and partition coefficient come from EPA lab-pipe ranges, not measurements of your pipe. Wall uncertainty only varies wall thickness from 0.8 to 1.25 times your entry.
- **The history is not identifiable.** Several pasts fit the same results. The app shows competing histories, not a known truth.
- **No setting reaches 0.90 coverage on every case.** All coverage numbers are simulated. The tool comes out low in hard cases, and all options on is not a guarantee.
- **No switch adds batch exposure or a sealed outer pipe wall.** A one-time spill or soak and a sealed outside wall stay outside the model; every run shows a `MODEL LIMIT` line.
- **A model-mismatch warning means do not rely on the forecast or plan.** The check looks for one measurement that the best-fitting history cannot reproduce. Options do not remove mismatch. Get another lab test or check for missed flushes or a pipe outside scope.
- **The plan is not proven best.** It does not beat the best fixed schedule chosen in hindsight in the simulated benchmark.
- **The sample wait check describes numbers only.** A shift under 0.05 µg/L makes no real difference to the numbers; it makes no claim about the water.
- **Data problems and warnings do not validate the lab.** They flag format and consistency issues. They do not verify that a value is real or correct.
- **All numbers from your own data are simulated model output.** Entries labelled yours are not verified. The EPA lab mode is the only mode with real public laboratory measurements.
