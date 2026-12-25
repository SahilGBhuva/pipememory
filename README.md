# PIPEMEMORY

PIPEMEMORY is an open research prototype for benzene in polyethylene water service lines after wildfires.
Polyethylene pipe walls (HDPE, PEX) soak up benzene and release it into water that stands still.
The tool fits possible contamination histories to lab results from one service line.
It forecasts benzene in the first draw after a chosen stagnation time (default 72 hours) on a chosen day.
It ranks the next stagnation tests by how much each is expected to narrow that forecast.
It is decision support only. It does not certify water as safe.

All forecasts, histories and plans are simulated model output.
Inputs labelled "your data" or "your measurements" are your entries and are not verified.
The EPA lab mode uses real public laboratory measurements.

## DOWNLOAD

Release page: https://github.com/SahilGBhuva/pipememory/releases/tag/v0.4

On that page, look for `Source code (zip)`. The file is named `pipememory-0.4.zip`.

1. Unzip `pipememory-0.4.zip` into an empty folder and open a terminal there.
2. Run `python3 -m venv .venv`, then `.venv/bin/pip install -r requirements-dev.txt`.
3. Run `.venv/bin/python -m uvicorn app:app --port 8010` and open `http://localhost:8010/app`.

## Install and run

You need Python 3.12, `git` and a web browser.
The commands below use the virtual-environment path for Linux and macOS.
On Debian or Ubuntu you may also need the system package `python3.12-venv` (or `python3-venv`) so that `python3 -m venv` works.
`pip install -r requirements-dev.txt` (run inside the virtual environment) installs every Python package the app and the tests need. No other system package, font or browser plug-in is required: all fonts and chart files ship with the app and no page makes an outside request.

```bash
git clone https://github.com/SahilGBhuva/pipememory.git
cd pipememory
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m uvicorn app:app --port 8010
```

**How solid is this range?** After a finished Field run, the button `HOW SOLID IS THIS RANGE?` repeats the file three times with one setting changed (as set, sample wait 24 h more, detection limit doubled) and shows the forecast ranges at day 300 in µg/L with a plain line about how far they move. A saved case keeps the table; it shows again on open with `Range check on <date>.` and `Settings changed since this check.` if the settings changed.
**No internet needed after setup:** all fonts and chart files are local, and no page makes an outside request. For a start without a terminal, double-click `START PipeMemory.command` on Mac or `START PipeMemory.bat` on Windows. For a start without a terminal, see the [lab kit install note](lab_kit/INSTALL.md). To get the ZIP instead, use the GitHub **Code** button: the download page shows the size and SHA-256 for the file you download.
Leave the server command running while you use the app. Stop it with Ctrl+C.
Open `http://localhost:8010/app` in a browser.

## Start here

PIPEMEMORY is decision support for benzene in polyethylene water pipes after a wildfire. It fits possible contamination histories to lab results, gives a simulated 90% range for the first-draw benzene on a chosen day, and ranks the next stagnation tests. All forecasts, histories and plans are simulated model output, not measurements. It does not certify water as safe.

**First answer in five steps**

1. Open `http://localhost:8010/app` and choose **Field scenario**.
2. In **Your first run**, press **TRY AN EXAMPLE**. It loads 40 made-up rows and shows `This is example data. It is not your own data.` beside **LOAD YOUR OWN FILE**. For real data, press **LOAD A FILE** instead.
3. Check **Data check**, **Data warnings** and, when shown, **Data problems**. Use **FIX THIS ROW** to correct a row in a small file.
4. Check the **Detection limits** panel and its **Unit** select (`µg/L` or `mg/L`), then press **Run analysis**.
5. Read the answer: day-300 forecast **0.027–0.288 µg/L** (90% interval, simulated) and next test **flush on day 294, 3 d stagnation**. The **Sample wait check** and **Methods note** sit below step 3.

**The four main panels**

- **EPA lab evidence** — real public EPA lab measurements, with **Explore the EPA example** and the 7-step guided demo.
- **Field scenario** — the Field table, **Your first run**, **Data check**, **Data warnings**, **Data problems**, **Detection limits** and **Sample wait check**.
- **Custom investigation** — your pipe and lab rows, the five option switches, **Try a sample case**, **Load an example** and **Run analysis**.
- **All cases** — the saved cases table with sort, filter, **EXPORT ALL CASES** and **SAVE REPORT PACK**. Press **Saved cases** in the header, then **All cases** in that panel.

**Help** opens the quick guide, the **Words used here** glossary and the `?` links beside Field labels. The full guide with the Field table, limits, cases, report pack, data problems, display options and what the tool cannot do is [Using PipeMemory](docs/Using%20PipeMemory.md) (`docs/Using PipeMemory.md`).

## EPA lab example

The app opens in **EPA lab evidence** mode with real public EPA lab measurements.
On your first visit a welcome panel appears. Click **Explore the EPA example**.
The summary box near the top of chapter 01 shows the first answer:
day-27 forecast **1.64–5.58 mg/L** (90% interval, simulated) · next test: analyse the **day-20** extraction.
The chart in the evidence panel is titled **Extraction series · EPA Fig2a**.
It shows the median forecast line and the 90% and 50% forecast bands for the held-out day-27 target.
The model sees the first four measured days only (days 0, 1, 2, 3). The later days stay hidden.
Use **Take the guided demo · 7 steps** for a guided tour of the same example.
The landing page is at `http://localhost:8010/`.

## Run speed

On a normal laptop, a new forecast takes about 1 second (0.7 to 1.1 seconds), and a repeated warm forecast takes 0.03 to 0.8 seconds.
A 5,000-row Field run takes about 2.7–3.0 seconds direct, down from 7.9–9.7 seconds before the speed fix. A 20,000-row Field run takes about 9–10 seconds direct on this machine (target: about 12 s or less). A 5,000-row sample wait check takes about 1.6–2.0 seconds direct, down from 3.5–4.9 seconds. The browser check measured 2.7–6.1 seconds for the 5,000-row Field run at 1280 px, under the 8 s target on that machine.
When a run or a wait check takes more than 1 second, a working line counts real seconds (`Working. 3 s.`) with a **CANCEL** button. **CANCEL** stops that run, hides the working line and leaves the old result, chart, methods note and last run as they were.
Start the server with `PIPEMEMORY_DEBUG_TIMING=1` to add one result line: `Stage times (s): data check ...; fit ...; forecasts ...; strategies ...; chart data ...; writing the answer ...; total ...`. It is off unless the variable is `1`, `true`, `yes` or `on`.
For comparison, the footer has a **Use old slow path (comparison only; off by default)** switch that runs the old slow code. The measurements and profile are in [`results/forecast_timing.md`](results/forecast_timing.md) and [`reports/run_speed.md`](reports/run_speed.md).

## Check this copy

Click **Check this copy** in the header to open `http://localhost:8010/selfcheck` in a new tab.
It runs four fixed cases: the EPA Fig2b example, the Custom example, and two plain finite-difference cases (72-hour and 336-hour waits).
Each line shows the answer, the reference stored in this copy, the expected range, PASS or FAIL, and the gap in percent.
The two published examples use a 5% expected range around the reference; the plain finite-difference cases use 1%.
A short line at the top says: `A check passes when the answer is inside the expected range for this copy.`
The footer shows the version and the short build commit, in the form `PIPEMEMORY version 0.4 · build <short commit>`.
If any case fails, the page says: `This copy may be broken. Send back the failing case line, version 0.4, build <short commit>, and a screenshot of this page.`
The build commit is read from `PIPEMEMORY_COMMIT` (or `VERCEL_GIT_COMMIT_SHA`) when set, then from `git rev-parse --short=7 HEAD`, and is `unknown` if neither is present.
The page does not use or change your data, and it does not change the page address.
The header link opens it in a new tab, so your own data and the app address stay as they are.

## Use your own lab data

Open `http://localhost:8010/app?custom`, or click **Custom** at the top of the app.
On a wide screen the same button reads **Custom investigation**.

1. Choose the pipe material (`HDPE` or `PEX`).
   Both use the same modelled parameter ranges. The choice records the pipe type.
2. Enter the inner radius and wall thickness in cm.
   Accepted range: inner radius 0.3–3.0 cm, wall 0.1–1.0 cm.
   You can prefill these values from a measured EPA lab pipe.
   The app warns when the values are outside the measured EPA pipe range.
3. Enter one row per flush, in time order, or import a CSV.
   **Load an example** fills placeholder rows that are not real data.
   **Load EPA Fig2b lab data** fills the real EPA Fig2b lab rows in Custom so the five option switches can be tested.
   Native **EPA lab evidence** mode has no option switches.
4. In **3 Forecast and budget**, set the forecast day, **How long the water stands before you take the sample**, lab budget, decision focus and threshold.
   **How long the water stands before you take the sample** is a whole number of hours from 1 to 2000 (default 72).
   Waits above 168 hours show a short warning: `Past 168 hours the middle can sit low in one run. It is not low on average. Treat the range as the answer.` Next to the warning is a button, **Use a larger history ensemble**. One click switches that option on and runs the forecast again. The model limits give the full check detail.
   Forecast day is a whole day from 1 to 365 (default 57).
   Lab budget is 0–10 additional tests (default 3).
5. Tick **I confirm the sampling and flushing history**.
   The analysis will not run until you confirm it.
6. Click **Run analysis**.
   The status line under the button and the summary box in chapter 01 show the forecast and the next test.
   When a run takes more than 1 second, a plain line next to the run button counts real seconds (`Working. 3 s.`) with a **CANCEL** button. **CANCEL** stops the run, hides the working line and leaves one plain line `Run cancelled.`; the old result, chart, methods note and last run stay exactly as they were. A second press while a run is going shows `A run is already going.` and starts no second job. Fast runs do not show the working line.
   The chart is in the evidence panel, titled **Stagnation tests · your measurements**.
   The ranked next tests are in chapter 04 **THE NEXT MEASUREMENT**.
   The full plan and the export buttons are in chapter 06 **THE PLAN**.

The CSV template is at `http://localhost:8010/api/custom/template.csv`, or click **CSV template** above the table in the app.

The template rows (placeholders, not real data):

```csv
flush_day,stagnation_hours,result,detection_limit,sampled
0,72,12.5,0.5,yes
4,24,6.0,0.5,yes
6,24,,,no
8,72,9.0,0.5,yes
```

The downloaded template also starts with `#` comment lines. Replace the placeholder rows with your data.

CSV rules:

- Lines that start with `#` are comments and are ignored.
- `flush_day` is the flush day and can be a decimal day (for example 1.5). Day 0 is the first flush after contaminated water stopped entering the line.
- `stagnation_hours` is how long the water stood before that flush. It must be more than 0 and at most 720 hours.
- `result` is a number, `ND`, or `<DL` (for example `<0.5`).
- `detection_limit` is the laboratory reporting limit. Every sampled row needs a positive value.
  For a `<DL` result, the number after `<` is used if this cell is blank.
- `sampled` is `yes` or `no`. A row with `sampled=no` still counts as a flush in the history.
- Use the **Units** selector above the table in the app (`µg/L (ppb)` or `mg/L (ppm)`). The file has no unit column.
  Changing the units selector does not convert the numbers. Check them against the file.
- Non-detects and results below the detection limit are censored below that limit.
  They are never treated as zero or as proof of absence.
- The file can have at most 40 rows and 50 kB.
- Field data files accept up to 20,000 rows; a longer Field file is accepted and the tool reads the first 20,000 rows and says so. Long Field records show all rows read-only in the Field table so the page stays quick; small files keep editable rows.
- At least one row must be sampled.
- Tests must finish by the forecast day. New tests in the plan must finish 3 days before it.
- Enter every flush since day 0, including flushes that were not sampled.
  An omitted flush changes the wall inventory and can hide a model mismatch.

Worked answer for this example:

**Load an example** fills HDPE, inner radius 1.028 cm, wall 0.308 cm, forecast day 57, **How long the water stands before you take the sample** 72 hours, lab budget 3 and the table above in µg/L.
Tick **I confirm the sampling and flushing history**, then click **Run analysis**.
The page shows:

- Status line: `Day-57 first-draw forecast · How long the water stands before you take the sample: 72 hours: 3.16–5.50 µg/L (90% interval, simulated). 3 warnings in step 3.`
- Summary box: `day-57 forecast (How long the water stands before you take the sample: 72 hours) 3.16–5.50 µg/L (90% interval, simulated) · next test: flush on day 50, 3 d stagnation`
- Export file: `median 4.259 ug/L, 90% interval 3.164 - 5.5 ug/L`
- First ranked test: `Day 50: flush, 72-h stagnation, first draw`
- Step 3 block **What this answer rests on**:
  - `Forecast: Median 4.26 µg/L, 90% range 3.16–5.50 µg/L (day-57 forecast; How long the water stands before you take the sample: 72 hours; simulated).`
  - `Options used: none. All five option switches are off.`
  - `Options blocked or with no effect: none.`
  - `Warnings that matter most: 1) Exposure duration sits at the top edge of its modelled range (60% of weight in the outer 10%), so the forecast may be biased. 2) Wall diffusivity D sits at the top edge of its modelled range (46% of weight in the outer 10%), so the forecast may be biased. 1 more warning in the full list below.`
  - `In a one-at-a-time check from all options off, the lab-noise option moved this answer the most: 90% range from 3.16–5.50 to 1.65–6.70 µg/L. The rising-flow option barely moved it: 90% range from 3.16–5.50 to 3.17–5.62 µg/L.`

The status line calls chapter 03 "step 3".
The three warnings are two edge-of-range warnings (D and T_exp) and the general `MODEL LIMIT` line. They do not mean model mismatch.
The export has the same block under `## What this answer rests on` (numbers use `ug/L` in the export).
The **Report** button in the header and the **Print report** button in step 3 open the same clean one-page report and ask the browser to print it. The report is black text on white, with no app menus and no 3D stage, and prints on one page in A4 and Letter.
The page lists, in order: the scenario and what was entered (pipe, wall, inner radius, rows with days and results, detection limits, options on), the answer (all five quantiles, the 90% range, `p_exceed` with its threshold, the detection limit and the next test day), the recommended sample plan with days in plain words, the block "What this answer rests on", every warning in full, the model limits, and a footer with the app version, build ID and date.
It uses plain option names (for example "the lab-noise option") and no switch keys.
An opened case file prints the same report; the footer names the build that made the case file and the build that reran and printed it, and shows any saved-to-reopened difference line.
It works in EPA, Field and Custom modes; the Export plan Markdown remains available separately.
The same answer is recorded in [`results/summary.md`](results/summary.md).

The **Methods note** section under step 3 builds one plain paragraph for a lab notebook. It starts with `PIPEMEMORY version 0.4.` and gives the data source and file name (if any), number of points, Field rows read and used, sample wait, Field detection limit (with unit when entered in mg/L), forecast day, options on or blocked, top warnings, and the simulated forecast range. It makes no claim about water or health. **Copy note** copies the paragraph and changes to **COPIED**; if the browser blocks copy, a read-only box holds the text selected. The same paragraph appears under **Methods note** in the print report and saved report file.

**SAVE REPORT FILE** sits beside **Print report** on a finished run. It downloads the same one-page report as one self-contained HTML file named `pipememory-report-<case name or date>.html`, with no script and no outside request. The **Report** button in the header and **Print report** still open the browser print view.

These rows are placeholders, not real data.
The app sends your entries to the local server only to compute the result. It does not store them.

To hand a case to another lab, click **Save case** in the header, choose a clear file name, and save the one plain-text `.json` file. Send that file by email or file sharing. The other lab clicks **Open case** in the header, picks the file, and the app restores the inputs and options and runs the forecast again. The case opens with no build line when the reopened numbers match the saved numbers inside 0.1%: every quantile, `p_exceed` and every plan row. If any saved number differs by more than 0.1%, it opens with one line that names both builds and the largest difference. A damaged or out-of-range file is refused with the bad field and its allowed range, before the page changes, and shows no build line.

## Field scenario

Choose **Field scenario** at the top. Chapter 02 holds the **Your first run** guide, **Load field data file**, **Detection limits**, **Data check**, **Data warnings**, **Data problems** and the Field table. The finished answer and the **Sample wait check** and **Methods note** sections are in chapter 03.

**Your first run.** This panel has four steps: **Load a data file**, **Check the data**, **Set the detection limit** and **Run the check**. Its buttons **LOAD A FILE**, **CHECK THE DATA**, **SET THE LIMIT** and **RUN THE CHECK** only move focus to the matching control; they never tick a step or start a run. Step 1 has **TRY AN EXAMPLE** first and **LOAD A FILE** second. **MAKE A SHEET FROM THE EXAMPLE** sits beside them and saves `pipememory-example.xlsx` (sheet `Example data`) for practice. A count line shows `N of 4 done`; after you choose **Field scenario** it starts at `1 of 4 done`, because only the valid default detection limit is done. The first automatic preview run does not tick step 4; press **Run analysis** or change a Field control to finish a run. When all four are done the panel says `Your first run is done.` and shows **HIDE THIS**. Hiding stores a choice for this guide only, under its own local key. **RESET DISPLAY** does not bring it back; **SHOW YOUR FIRST RUN** in **Help** does, and closes Help first. A user with saved cases sees the panel hidden at first. At 390 px it collapses to **SHOW STEPS** and **HIDE STEPS**.

**TRY AN EXAMPLE.** The example button loads the built-in teaching file `Example data (40 made-up rows)` with forecast day 300. A notice above the Field table says `This is example data. It is not your own data.` beside **LOAD YOUR OWN FILE**. While the example or its result is in use, **Save case** and **SAVE REPORT PACK** are off and give a screen-reader reason. **Run analysis** gives day-300 forecast `0.027–0.288 µg/L` (90% interval, simulated) and next test `flush on day 294, 3 d stagnation`. Loading a real file replaces the example; reload starts again with the usual default row.

**Field data file.** **Load a data file** accepts CSV, TXT or Excel `.xlsx` (load button or drop it on the Field file bar). CSV and TXT may use a comma or point decimal, `;` or tab separator, a leading byte-order mark, and ISO, day-first, dotted or `4 Mar 2019` dates; unclear dates stop with a plain message and a day-first or month-first choice, and a read line such as `Read 2 rows. Decimal comma.` is shown. Results include a plain `WHAT THIS MEANS` paragraph in ordinary words. `SAVE A BACKUP` and `RESTORE FROM A BACKUP` move every saved case, run and range check to a new computer. Required columns are a day column (`day`, `sample_day`, `flush_day` and related names) and a value column in µg/L (`value`, `result`, `benzene_ug_l` and related names); optional columns are `stagnation_hours` (default 72) and `detection_limit` (default 0.5 µg/L). `#` comment lines are ignored. An `.xlsx` file uses the Python standard library only (`zipfile` and `xml.etree`), reads the first sheet only, takes its first row as the header row, accepts the same header names as CSV, and shows which sheet was read. It is refused with one plain line saying what to do for a file that is not a real `.xlsx`, a sheet with no rows, a header without a day or value column, or a formula or text in a numeric column. A Field file can be up to 900 kB and the tool reads the first 20,000 rows. A longer file or sheet is accepted with `This file is long. The tool reads the first 20,000 rows.` Files with more than 200 rows show all rows read-only; 200 rows or fewer stay editable. **RUN MANY FILES** beside **LOAD A FILE** runs up to 20 CSV, TXT or XLSX files at once with the settings on screen and shows one table with a CSV export.

**RUN MANY FILES.** RUN MANY FILES beside LOAD A FILE runs up to 20 CSV, TXT or XLSX files at once with the settings on screen. It shows one table while it works and after: file name, rows read, the forecast-day range, the wait answer in short words, and a warning mark. A file that will not load is marked with the reason and the rest keep going. Press CANCEL to stop; rows already done stay. EXPORT THIS TABLE saves the shown table as `pipememory-many-files.csv`. Click a row to open that file as the current file.

- Pick up to 20 CSV, TXT or XLSX files.
- Read the table: rows read, range, wait answer, warning.
- Click a row to open that file as the current file.
- Press EXPORT THIS TABLE to save the table as `pipememory-many-files.csv`.

Limits: up to 20 files at once; formats CSV, TXT and XLSX; each file up to 900 kB with the first 20,000 rows read, the same limits as a single file.

**Data check.** A chosen file shows a read-only **Data check** block: the file name, `Rows read: N · First day: X · Last day: Y`, the read time (`Read N rows in X s.`), `Data looks ready.` or `This file cannot be used.` with the reason, and a table of the first 5 rows under `day` and `value (µg/L)`. For an `.xlsx` file it also shows `Sheet read: <sheet name>`. **Data warnings** is a separate plain list with a count line such as `4 data warnings`. It flags fewer than 6 points, a gap over 60 days, a day listed twice, a value of zero or below zero, every value the same, and a first day after a last day. Warnings never stop a run.

**Data problems.** When a chosen file has unusable rows, a **Data problems** panel opens under the Field table. Its headings are **Row**, **Time**, **Value** and **What is wrong**. The problem words are `Empty cell.`, `Time is not a number.`, `Value is not a number.`, `Negative value.`, `Time is not later than the one above.` and `File is too short to use.` The count says `1 row needs a fix.` or `N rows need a fix.` For small files each row has **FIX THIS ROW**, which puts focus on that row's value box. For long files the panel shows `Long files are read-only. To fix a value, use a smaller file.` The table shows at most 200 problem rows and says `Showing the first 200 of N problem rows.` above that. **EXPORT PROBLEM ROWS** downloads `pipememory-problems-<date>.csv` with every problem row, including rows beyond the first 200. Data problems never block a run.

**Detection limits and units.** The **Detection limits** panel above the Field table shows the current limit in the chosen unit, such as `0.5 µg/L on all 7 rows`. Its **Unit** select has `µg/L` (default) and `mg/L`, and the note says `Data is in µg/L. The limit can be entered in mg/L.` Values in the `µg/L` column, chart, Data check, warnings, report and methods note stay in µg/L and are never converted. A Field file's values can be in µg/L or mg/L: choose the **Data unit** select before loading; mg/L values are multiplied by 1000 and shown as µg/L. The limit is converted at `1 mg/L = 1000 µg/L`. The accepted range is `1e-6` to `1.79e6 µg/L`, or `1e-9` to `1790 mg/L`. A bad limit keeps the old value and shows the reason. The chosen unit is kept in the case file, methods note, print report and saved report file. A Field file may also carry its own detection limit in a column named `detection limit`, `detection_limit`, `dl`, `reporting limit` or `reporting_limit`; then each row uses its own limit, a blank or 0 row uses the field limit and shows `Row n: no detection limit. Using the field limit.` in Data problems, and the Limits panel says `This file has its own detection limits.` with the range (for example `1 to 10 µg/L`). A file without that column uses the single field limit, and answers stay the same when every row carries the same limit as the field value.

**Field table.** Columns are **flush day**, **stagnation**, **sampled**, **µg/L**, **DL** and **source**. Stagnation choices are 8 h, 1 d, 2 d and 3 d. Leave a value blank or enter `ND` for a non-detect; it is censored below the detection limit, not zero. **+ Add measurement** adds a row; **Reset to simulated defaults** restores the synthetic start. On an editable row, click the value or press Enter to change it. Saving a value edit shows `Row changed.` and adding a row shows `Row added.`, each with **UNDO** for 10 seconds; both clear the old result until **Run analysis**. The **source** column shows `simulated` or `user` (and `example` for the teaching rows). Tick **Every flush since day 0 is entered above, including flushes that were not sampled** before a real run; without it the app shows `Flush log not confirmed: forecasts are provisional.`

Field scenario also has **How long the water stands before you take the sample** in step 02.
It is a whole number of hours from 1 to 2000 (default 72), starting on day 57.
Waits above 168 hours show the short warning.
EPA lab evidence stays on its day-27 extraction (3-day stagnation), fixed by the paper.

## Case files, saved cases and All cases

**Save case** in the header asks for a file name and note, downloads one plain-text `.json` file (default name `pipememory-field-case.json` or the matching scenario name), and adds the case to **Saved cases on this device** in local storage. **Open case** in the header picks a saved case file and reruns it. The other lab opens the same file the same way. A matching rerun has no build line; a difference over 0.1% in any quantile, `p_exceed` or plan row shows one line naming both builds and the largest difference. A damaged or out-of-range file is refused before the page changes, with the bad field and its allowed range, and shows no build line.

Press **Saved cases** in the header to open the **Saved cases** panel without a CSV file. The **Import cases** button in the header picks a CSV file written by **Export all cases**; after the import, the same **Saved cases** panel lists the cases. There you can search by case name or note, edit a note (saving it returns focus to the saved note), delete with **Delete this case?** / **YES, DELETE** and **UNDO**, and use **SAVE CASE FILE** to download `pipememory-case-<case name or date>.json` or **OPEN CASE FILE** to add a `.json` case file to the saved list without changing the current result. A name already in the list gets ` (2)`. Opening a case from that list reruns it.

When a run finishes and a saved case with the same name is on this device, one plain line sits under the answer: `Last saved on <date>: <range> µg/L. This run is higher, lower, wider or narrower by <amount>.` It compares the shown 90% range, using the same low and high figures and unit as the answer, with the latest saved run of that case. Equal shown ranges say `This run is the same as the last saved one.`, and with no same-name saved case or with example data no line shows. The line is screen only and does not change CSV export, the report pack or the print report.

**All cases** opens the table of every saved case on this device, newest first. The columns are **Case name**, **Date saved**, **Rows**, **Detection limit**, **Wait check** and **Data check**. Press a column heading to sort by it; press it again to flip the direction. A missing `-` stays at the bottom. A **Filter by case name** box and **Only cases that need more samples** tick box work together. The count line reads `Showing X of Y cases.` and adds hidden ticks, for example `8 ticked.` With no saved cases it says `No saved cases yet.`; no filter match says `No case matches that.` Click a row or case name to open that case. Each row has **RENAME**: it opens one field filled with the current name, with **SAVE NAME** and **CANCEL**; Enter saves and Escape cancels. A blank name says `A case needs a name.`; a name already used by another saved case says `That name is already used.`; spaces at both ends are trimmed and a name can have at most 240 characters with no control characters. A rename changes only the name, keeps the data, note, saved result and date, and shows `Case renamed.` with **UNDO** for 10 s. The list order and any sort or filter stay as they are, so the renamed case stays where it was until the list is sorted again. **EXPORT ALL CASES** saves `pipememory-all-cases-<date>.csv` with the six columns plus the full **Note**, in shown order. **SAVE REPORT PACK (N)** saves `pipememory-report-pack-<date>.html` for the ticked shown cases: a cover page with the date, case count and table, then one page per ticked case with that case's single report text. Both show the new name after a rename. The pack has no script and makes no outside request. An unreadable case page says `This case could not be read.` **SAVE REPORT PACK** is off while example data is loaded.

**Run all saved cases** in the header checks and reruns up to 20 saved `.json` files with the normal calculation and shows one table row per case. **Import cases** in the header picks the CSV written by **Export all cases** and reads valid rows into the saved list in the **Saved cases** panel; invalid rows are skipped with the reason.

## Display options

At the top of chapter 01, **Display** has two checkboxes, **LARGER TEXT** and **HIGH CONTRAST**, both off by default, and a **RESET DISPLAY** button.
**LARGER TEXT** makes screen text about 25% larger; **HIGH CONTRAST** uses a white background, black ink, dark accents and solid focus outlines.
Both choices are remembered on this device. **RESET DISPLAY** turns both off and announces once.
These options change the screen only. The print report, saved report file, report pack, methods note and results keep their usual layout and numbers, and the Display section is hidden in print. **RESET DISPLAY** does not change **Your first run** or the Result chart toggle.

## Help and glossary

**Help** in the header opens **PIPEMEMORY quick guide** with the 10-step Custom walkthrough and four local pictures. The Help header also has **Check this copy**, **What is new**, **Limits**, **SHOW YOUR FIRST RUN** and **Close**. The body has **Try a sample case**, a link to [Using PipeMemory](docs/Using%20PipeMemory.md), and **Words used here** with nine terms: detection limit, budget, sample wait check, sigma, stagnation, forecast day, ensemble, case and data check. The `?` links beside the Field table and **Detection limits** labels open Help at the matching word; each has a screen-reader name `What is <term>?`. Closing Help from a `?` link returns focus to that `?` link; closing it from **Help** returns focus to **Help**. Every panel returns focus to the control that opened it.
The **Limits** panel holds fixed words under **What the tool does**, **What it assumes**, **What it cannot tell you** and **When to look again**, with no case data. It uses the Field words: day forecast range, sample wait, detection limit and µg/L. **What is new** shows the first section of `CHANGELOG.md`. All of Help, its pictures and the guide link work offline with no outside request.

## What the answer numbers mean

- **Middle forecast (`q50`)** is the median of the model's simulated forecasts.
  Half of the simulated forecasts are below it and half are above it.
- **90% interval (`q05` to `q95`)** is the middle 90% of the simulated forecasts.
  It is a simulated range, not a guarantee that the true value lies inside it.
- **50% interval (`q25` to `q75`)** is the middle 50% of the simulated forecasts.
  The chart draws it as the inner band. The export prints the median and the 90% interval.
- **Coverage** is the simulated share of known true values that fell inside the 90% interval.
  The target is 90%. No setting reaches 90% on every tested case.
- **Exceedance probability** is the modelled chance that the forecast first draw is above your threshold.
  It is a model output, not a compliance determination.
- **Warnings** appear in chapter 03 **COMPETING HISTORIES**, under Diagnostics.
  The status line calls this "step 3".
  **MODEL MISMATCH** means no modelled history fits your measurements. Do not rely on the forecast or plan.
  Other warnings flag edge-of-range inputs, structure issues, low effective sample size and non-detects.
- **What this answer rests on** is the block at the top of chapter 03 (step 3).
  It gives the forecast median and 90% range, which option switches were used, which were blocked or had no effect, the top two warnings, and a one-at-a-time option check.
  The check turns one switch on alone, with the other four off, and compares the 90% range with all five off.
  It measures how far the range ends move, not whether an option is right for your pipe.
  Blocked options are listed but not ranked. The export repeats the block under `## What this answer rests on`.
- In Custom investigation, your entries are **your measurements** and are not verified.
  Every history, forecast and plan computed from them is **simulated model output**.

## Sample wait check

After a finished Field or Custom run, the **Sample wait check** section below step 3 reruns the same case at its own wait, then +24, +72 and +168 hours, and at the 2000-hour cap. Every wait stops at 2000 hours. The table has the headings **Sample wait (hours)**, **Day forecast range** and **Change from own wait (low / high)**, and marks the case's own wait row. The help line says a shift under 0.05 µg/L at both ends makes no real difference to these numbers. **Download table (CSV)** saves `pipememory_sample_wait_check.csv` with the same rows.
The check does not change the main forecast. A 20,000-row Field check uses the first 20,000 rows and says so; its working line appears after 1 second with **CANCEL**. EPA lab evidence has no Sample wait check section.

## Sample wait check validation

Plain finite-difference answer (N=80, dt=0.00125 days) against the app with lab budget 0 and the default seed (seed 0).
Values are in µg/L, except the short-exposure exposure time is 5 days instead of 21 days.

| Case | Wait (h) | Plain | App median | 90% range | Gap |
|---|---:|---:|---:|---|---:|
| Thin wall | 24 | 2.7259 | 2.5160 | 1.7980–3.1670 | −7.70% |
| Thin wall | 72 | 3.3932 | 3.1710 | 1.9720–4.4920 | −6.55% |
| Thin wall | 168 | 3.6484 | 3.4260 | 1.8200–5.4680 | −6.10% |
| Thin wall | 336 | 3.4993 | 3.2260 | 1.4390–6.0720 | −7.81% |
| Thin wall | 720 | 2.7698 | 2.4380 | 0.8073–6.3760 | −11.98% |
| Thin wall | 2000 | 1.1210 | 0.9176 | 0.1145–5.1750 | −18.14% |
| Thick wall | 24 | 2.4500 | 2.5070 | 1.9290–3.0310 | +2.33% |
| Thick wall | 72 | 3.3174 | 3.3380 | 2.5810–4.0600 | +0.62% |
| Thick wall | 168 | 3.9169 | 3.9540 | 2.9380–4.9940 | +0.95% |
| Thick wall | 336 | 4.2578 | 4.2860 | 3.0580–5.7690 | +0.66% |
| Thick wall | 720 | 4.3179 | 4.3000 | 2.9140–6.4890 | −0.41% |
| Thick wall | 2000 | 3.6985 | 3.6210 | 2.2490–6.4510 | −2.09% |
| Short exposure (5 days) | 24 | 1.1486 | 1.1440 | 0.9303–1.4180 | −0.40% |
| Short exposure (5 days) | 72 | 1.5291 | 1.5340 | 1.2710–2.0220 | +0.32% |
| Short exposure (5 days) | 168 | 1.7726 | 1.8340 | 1.4420–2.6440 | +3.47% |
| Short exposure (5 days) | 336 | 1.8818 | 1.9540 | 1.4910–3.2040 | +3.84% |
| Short exposure (5 days) | 720 | 1.8400 | 1.9490 | 1.3310–3.6470 | +5.93% |
| Short exposure (5 days) | 2000 | 1.4411 | 1.5030 | 0.8003–3.5530 | +4.30% |
| Long stagnation | 24 | 2.2140 | 2.1830 | 1.7770–2.5840 | −1.40% |
| Long stagnation | 72 | 3.0143 | 2.8700 | 2.4150–3.3890 | −4.79% |
| Long stagnation | 168 | 3.6126 | 3.3560 | 2.8220–4.1900 | −7.10% |
| Long stagnation | 336 | 3.9989 | 3.5670 | 2.9470–4.7610 | −10.80% |
| Long stagnation | 720 | 4.1413 | 3.5610 | 2.7210–5.2770 | −14.01% |
| Long stagnation | 2000 | 3.4372 | 2.7620 | 1.4840–4.9220 | −19.64% |

Seed 0 is one random draw from the 300×90 history ensemble.
A 50-seed study at the same waits (thin wall, thick wall, a wider thin wall and a narrower thick wall) found no low middle at long waits.
At 2000 hours the median across 50 seeds was:
thin wall 1.2010 µg/L (+7.14%, plain 1.1210; seed 10–90% range 1.0800–1.3944);
thick wall 3.7634 (+1.76%, plain 3.6985);
wider thin wall 1.0414 (+11.14%, plain 0.9370);
narrower thick wall 4.3033 (+0.32%, plain 4.2895).
The app physics at the true values matched the plain finite-difference answer within 0.30% at every wait (0.03% at 2000 hours).
No single physical suspect caused the seed 0 low middle: in one-change tests at 2000 hours, a finer wall grid shifted the median gap by +0.05 percentage points, a finer time step by 0.00, decay of 0.005 per day by −7.04, a sealed outer wall by +450.85, and halving the mixed water volume by +84.58.
The off-by-default **Use a larger history ensemble** option gives a steadier middle: on the thin wall at seed 0 it moved the 2000-hour median from 0.9176 to 1.1273 µg/L (plain 1.1210).
The full study and tables are in [`results/long_wait_median_study.md`](results/long_wait_median_study.md).

## Switch guide

All five switches are off by default.
All numbers here are simulated model results, not lab or field evidence.
The full guide is at [`results/README.md`](results/README.md).
Final matrix numbers are in [`results/summary_matrix.json`](results/summary_matrix.json) and [`results/summary.md`](results/summary.md).

| What you see in the data | What to turn on | Simulated coverage | What it cannot do |
|---|---|---|---|
| Clean stagnant lab case: wall measured, low noise, results fit well. | Leave all switches off. Tick **Use a larger history ensemble** for a slightly wider range, a longer run time, and a steadier middle at long waits. | Defaults: control 0.88. Larger ensemble: control 0.91. It uses 243,000 histories instead of 27,000 and is about 8 times slower for a forecast-only refit. On the thin-wall 2000-hour check at seed 0, it moved the middle from 0.918 to 1.127 µg/L (plain 1.121). | No switch can fix a problem the data do not show. All five switches on makes the control 90% range about 50% wider (mean log width 0.354 to 0.534). A physics change or bias correction is not the fix for seed noise: across 50 seeds the 2000-hour middle was not low. |
| Tests are back-to-back with no gap (a lab soak or changeout series). | Leave both flow switches off. | If a flow switch is on, the app blocks the flow answer. It says the flow answer is not supported by this protocol and shows the stagnant answer as the one to use. The switch stays on. | Flow switches cannot show flow from back-to-back tests. The same data also fit stagnant gaps. Collect a test with an idle gap if flow matters. |
| Wall thickness is not reported, or could be off by more than about 25%. | Get a better wall measurement first. Tick **My wall thickness is uncertain** only if the entered wall is likely within about 25%. | The switch varies the wall from 0.8 to 1.25 times the entered value. It shows three quick answers and their spread in chapter 03 Diagnostics and the export. Wall study: half wall 0.50 to 0.53, third wall 0.40 to 0.40, 2.5 times wall 0.90 to 0.87, nominal 0.90 to 0.90. It gave no real gain. | It cannot rescue a wall typed far wrong. The inner radius is not varied. |
| Results scatter widely around the fitted model (strong lab noise). | Tick **Estimate the lab noise level from my results**. | It estimates noise from leave-one-out residuals. It needs 3 detected results and never lowers the noise. 2x noise coverage rises from 0.63 to 0.85. Control rises from 0.88 to 0.90. All five changes rise from 0.37 to 0.78. | It still stays below 0.90 on 2x noise and all five changes. A high noise estimate can also mean model mismatch. Get repeat lab tests or more results to tell them apart. |
| Clean-water flow likely between tests (normal use). | Tick **Water may have flowed between tests (normal use)**. | It mixes stagnant gaps, full-gap flow and a partial flowing gap. Flow study: coverage 0.27 to 0.90. With the larger ensemble: 0.38 to 0.91. | It has no flow-rate measurement and does not cover every time pattern. A rising ramp still fails with this switch (0.46). Tick the ramp switch if water use may rise over time. |
| Water use may rise steadily over time (a ramp). | Tick **Flow may ramp up steadily between tests**. | It adds a rising ramp to the flow mixture and replaces the flowing-use switch. Matrix: flow coverage 0.87 with the default ensemble and 0.90 with the larger ensemble. | It cannot cover falling ramps or other flow shapes outside its four cases. It is still a simulated model, not a flow measurement. |
| The outer wall is sealed off from the surroundings. | No switch helps. | All options on gives sealed-wall coverage 0.84. | No switch models a sealed outer wall, and coverage stays below 0.90. Get another lab test or ask an engineer about the outer boundary. |
| Exposure was a one-time batch soak or spill, not constant contaminated water. | No batch switch exists. | All options on gives batch-exposure coverage 0.93 when batch is the only change. | No switch models batch exposure. All five changes together drop to 0.81. If the exposure history matters, get another lab test and treat the range as provisional. |
| All five problems at once (wrong wall, sealed outer wall, batch exposure, flowing use, strong noise). | You can tick all five switches, but they cannot make this case safe. Get another lab test or better wall and pipe data. | All options on gives the highest or tied coverage in every case: control 0.93, wall 0.92, sealed 0.84, batch 0.93, flow 0.90, noise 0.89, all five 0.81. | All five is still 0.81 (19 of 100 truths missed). Do not treat all-on as a guarantee. |
| A model-mismatch warning appears. | No switch helps. Do not rely on the forecast or plan. Get another lab test or check for missed flushes or a pipe outside the model's scope. | Switches change the flow structures, wall range or noise estimate inside the model. They do not remove the model-mismatch warning. | A higher noise estimate does not clear mismatch. All switches on still gives the warning on 11 of 100 all-five cases. |

## Honest limits

- **All coverage numbers are simulated.** The matrix uses one seed and 100 in-prior truths per case.
  These are not field results and not lab validation of your pipe.
- **Scope: benzene in polyethylene only.** The model covers HDPE and PEX-b. PEX-a was not tested by EPA.
  It does not cover copper, PVC or other contaminants.
- **Stagnant-pipe physics.** The EPA physics was validated on stagnant lab pipe at 19–22 °C, not on flowing, heated or fire-damaged pipe.
  The flow switches are opt-in and experimental.
- **Your pipe parameters are priors.** Wall diffusivity and partition coefficient are drawn from EPA lab-pipe ranges.
  They are not measured for your pipe. Wall uncertainty only varies the wall from 0.8 to 1.25 times your entry.
- **The history is not identifiable.** Different exposure histories fit the same lab results.
  The app shows competing histories, not one known truth.
- **No setting reaches 0.90 coverage on every case.**
  Defaults: clean 0.88, flowing use 0.27, 2x noise 0.63, all five changes 0.37.
  Adaptive noise: 2x noise 0.85, all five changes 0.78.
  Flow ramp: 0.87 with the default ensemble, 0.90 with the larger ensemble.
  All options on: 2x noise 0.89, all five changes 0.81.
  All-options intervals are wider: mean log width 0.532–0.826.
- **The tool comes out low in hard cases.**
  Across all 4,200 matrix rows, the median signed error is -4.7% (60.4% of runs are low).
  Clean control: -2.9% (55.8% low).
  Wrong-physics cases: -4.4% to -10.2%.
  All five changes: -10.2% (69.3% low).
  Upper-tail misses outnumber lower-tail misses (17.1% vs 4.5% overall).
  All 19 all-options all-five misses are above their upper 95% bound.
- **The upper 95% bound is not a 95% guarantee.**
  The truth sits under it 82.9% overall and 81.0% on all five with all options on.
  This check is not a calibrated interval. It was not added to the app.
  The default 90% interval and correction factor were not changed.
- **The mismatch warning is imperfect.**
  It still fires on 11 of 100 all-five cases with all options on.
  With adaptive noise on, the mismatch test uses the starting noise level.
  A high noise estimate can mean the model fits badly, not only that the lab is noisy.
- **The plan is not proven best.** In the simulated benchmark it does not beat the best fixed schedule chosen in hindsight.
  Physics that fits EPA lab data does not transfer to an independent crude-oil lab experiment.
- **Sample wait check.** Against the plain finite-difference solver at 24, 72, 168, 336, 720 and 2000 hours, the 90% range covered the plain answer at every wait on thin-wall, thick-wall, short-exposure (5-day) and long-stagnation synthetic cases.
  The seed 0 median gap was at most about 8% up to 168 hours, then grew to about 18–20% at 2000 hours for thin walls and long stagnation.
  Seed 0 is one random draw from the 300×90 history ensemble. Across 50 seeds, the 2000-hour median was +7.14% on the thin wall, +1.76% on the thick wall, +11.14% on a wider thin wall and +0.32% on a narrower thick wall.
  The app physics at the true values matched the plain finite-difference answer within 0.30% at every wait (0.03% at 2000 hours).
  One-change tests of the time step, wall boundary/grid, outside boundary, sample mixing and decay did not produce the seed 0 low middle; the full suspect tables are in [`results/long_wait_median_study.md`](results/long_wait_median_study.md).
  The off-by-default **Use a larger history ensemble** option moves seed 0 closer to the plain answer at every wait (thin wall 2000 hours: 0.918 to 1.127 µg/L, plain 1.121).
  Waits above 168 hours show the short warning. The full table with the long-stagnation case is in **Sample wait check validation** above.
- **This is not a safety determination.**
  PIPEMEMORY does not certify water as safe, recommend lifting advisories, or replace required regulatory sampling.
  A non-detect is not proof of absence.

## What the app refuses and what it only warns about

The form checks your entries before it calls the solver. A refused entry disables **Run analysis** and shows the reason under the button; no run starts. A warning still lets you run.

| What you enter | What the app does | What you see |
|---|---|---|
| Wall thickness or inner radius missing, not a number, or outside the pipe range (wall 0.1–1 cm; inner radius 0.3–3 cm). | Refuses. | A message says which value is wrong; the button stays disabled. The API also refuses missing geometry. |
| Flush days out of order, two flushes on the same day or overlapping, or a flush day outside 0 to 365 days. | Refuses. | A message names the rows or the day field. |
| Stagnation zero, negative, not a number, or over 720 hours. | Refuses. | A message names the row. |
| A result that is not a number, `ND`, or `<DL`; a detection limit that is not positive or a number, or is outside `1.0e-6` to `1.8e+6 µg/L`; `<x` that disagrees with the detection limit; a result above `1.8e+6 µg/L`. | Refuses. | A message names the row and the limit. |
| Empty table. | Refuses. | A message asks for at least one row or a CSV import. |
| No row is sampled (every row is a flush only). | Refuses. | A message says at least one row must have a lab result (sampled). |
| A test ends after the forecast day. | Refuses. | A message names the row and says to move the forecast day later. |
| Lab budget not a whole number from 0 to 10; forecast day not a whole day from 1 to 365. | Refuses. | A message says what range is allowed. |
| How long the water stands before you take the sample is not a whole number of hours from 1 to 2000 (for example 0, −1, 12.5, 2001, blank, or text). | Refuses. | A message says: `How long the water stands before you take the sample must be a whole number of hours from 1 to 2000.` Custom disables **Run analysis**; Field shows the message under the input. The API also refuses. |
| How long the water stands before you take the sample is above 168 hours (for example 336 hours). | Warns and runs. | A warning says `Past 168 hours the middle can sit low in one run. It is not low on average. Treat the range as the answer.` In Custom, a button next to the warning says **Use a larger history ensemble**; one click switches the option on and runs the forecast again. Step 3, the export and the print page show the warning. |
| Fewer than 3 detected results (for example one or two detected rows, with or without unsampled flushes). | Warns and runs. | A warning says there are fewer than 3 detected results; with one or two results a wrong model usually cannot be detected yet. |
| A flow switch is on and every test starts as the previous test ends (no idle gap). | Blocks the flow answer and runs the stagnant model. The flow switch stays on. | A warning says `STAGNANT SOAK PROTOCOL: FLOW ANSWER BLOCKED`, names the option, and says to use the stagnant answer. Step 3 and the export show it. |
| Wall uncertainty is on and the 0.8-1.25x wall range cannot reach the measured lab-pipe range 0.16-0.337 cm (for example 0.6 cm). | Runs with the option off: the entered wall stays fixed. The switch stays on. | A warning says `WALL OPTION NOT USED` and gives the wall and the range. Step 3 and the export show it. |
| Lab noise estimate is on with fewer than 3 detected results. | Runs with sigma fixed at 0.15. The switch stays on. | A warning says `NOISE OPTION NOT USED` and gives the count. Step 3 and the export show it. |
| Larger history ensemble is on with fewer than 3 tests that have lab results. | Runs with the default 300x90 ensemble. The switch stays on. | A warning says `LARGER ENSEMBLE OPTION NOT USED` and gives the count. Step 3 and the export show it. |
| Flow ramp is on and the detected results do not rise, with idle gaps. | Still runs the four-case mixture; it is not blocked. | A warning says `RAMP OPTION LIMIT` and says the ramp option has no falling case. Step 3 and the export show it. |
| Forecast day is too soon for any new test to finish 3 days before it. | Runs with a forecast and no plan. | A warning says `NO ROOM FOR NEW TESTS` and asks you to move the forecast day later. Step 3 and the export show it. |
| Forecast day is more than 120 days after the latest test. | Runs. | A warning says `LONG HORIZON` and notes that the model assumes the line stays stagnant for the whole time. Step 3 and the export show it. |
| The protocol was a one-time batch soak, or the outer wall is sealed. | No switch exists for batch exposure or a sealed outer wall. The app keeps the held-exposure + sink-wall default. | Every run shows the `MODEL LIMIT` line in step 3 and the export: no switch adds batch exposure or a sealed outer wall. Ask an engineer or get another lab test. |
| Result below its own detection limit (including a very small value such as `1e-300`). | Warns and runs. | A message says it is treated as a non-detect (censored below the limit), not a measured value. If all results are non-detects, a further warning says a non-detect is not proof of absence. |
| Large result inside the hard limit, up to `1.8e+6 µg/L`. | Runs with warnings. | The results show solver warnings, such as model mismatch or posterior edge warnings. |
| Lab budget 0. | Runs with a note. | The plan says the lab budget is 0, so no test is recommended. |
| Units switched after data are entered. | Warns, unticks the confirmation, and asks you to confirm again. No hard block. | A note says numbers were not converted, and the confirmation step appears again. After you confirm again, the run uses the numbers as typed. |

## Tests and checks

```bash
.venv/bin/python -m pytest -q
for f in web/js/*.js; do node --check "$f"; done
```

The full suite takes about 3 minutes.
The full test suite passes, with expected failures (xfailed) that document known limits; see [`CHANGELOG.md`](CHANGELOG.md) for the current count.
The JS syntax check passes.
`tests/test_case_file.py` checks that a saved case reopens with the same numbers inside 0.1% and no build line, that a different build with matching numbers also shows no build line, that a saved quantile changed by 2% shows one line naming both builds, the q50 and the difference, and that a damaged or out-of-range file is refused with the bad field and its allowed range and no build line. It also opens the saved example file `results/lab-a-to-lab-b-custom-case.json` and checks that its numbers come back inside 0.1% on this build with no build line.
The independent finite-difference check is in `tests/test_independent_fd_check.py`.
It prints the convergence table for halving both steps twice and compares the app forecast with a plain solver on synthetic thin-wall, thick-wall, short-exposure (5-day) and long-stagnation cases. It also compares the long-stagnation case at 72 h and 336 h, and sweeps 24, 72, 168, 336, 720 and 2000 h on all four cases against the plain solver for the same wait.
`tests/test_long_wait_median_study.py` holds the long-wait finding: the app physics at the true values matches the plain solver at 2000 h, seed 0 is a low draw, the median over 20 seeds is not low, and the larger history ensemble option moves seed 0 closer to the plain answer.
`tests/test_forecast_fast_path.py` checks the fast path against the old slow path inside 0.1% at every wait in the sweep, seed for seed, for EPA, Custom and Field. It also checks that the slow-path switch is off by default and that bad switch input is refused.
The print-report tests check that the report text matches the screen answer, the section order, the scenario, inputs with units, options on, all five quantiles, `p_exceed`, the detection limit, the full sample plan with days in plain words, every warning in full, the build ID foot, opened-case builds and difference lines, the table rows, plain option names without switch keys, and the report API. One test ties every reported forecast number to the forecast result and changes those numbers to show the report cannot drift.
The custom-mode and API tests include bad-input checks: missing or out-of-range geometry, row order and overlap, detection-limit limits, below-limit results, very large and very small values, budget or forecast text, and the sample wait in Custom and Field (whole hours 1 to 2000, with a warning above 168 hours).
The self-check tests compare the four fixed cases with their stored references, check the PASS lines and a forced FAIL line, check the build ID in the fail line, and check that the page script has no storage, history or address changes.
The build ID falls back to the `.git_archival.txt` commit value that git writes into the downloaded ZIP, so an extracted copy without `.git` still shows its short commit.
The self-check references are in `webapp/selfcheck.py`. To test a failing copy, change a reference value in a scratch copy only; never change the deployed copy.
The web pages load fonts, Three.js and D3 from local files under `web/fonts` and `web/vendor`; no page needs an outside request.
The offline tests check that the pages, fonts and vendor files are local, that the full license files are present, that the README links the install note, and that the lab kit files use Python 3.12 and ports 8000/8010.
The offline browser check on 20 December 2026 blocked every non-local request and loaded the landing page, EPA, Custom (run, export, print report and bad input), Field, the self-check, the pipe demo and the three explore pages: zero outside requests; all charts drew; the export downloaded; the print report opened; bad input showed its refusal.
The forecast browser check on 20 December 2026 measured cold and warm times for EPA, Custom and Field, and confirmed that the **Use a larger history ensemble** button beside the long-wait warning switches the option on and reruns the forecast in one click (900×270 = 243,000 histories). It saw no console errors and no outside requests. Results: [`results/forecast_timing.md`](results/forecast_timing.md).
The lab kit install note is [`lab_kit/INSTALL.md`](lab_kit/INSTALL.md).

## Reports and sources

- [`results/README.md`](results/README.md): short what-to-turn-on guide.
- [`results/option_not_used_check.md`](results/option_not_used_check.md): failure case for every switch, before/after table and the exact not-used messages.
- [`results/summary.md`](results/summary.md): final summary of all seven cases and six settings, and the worked example answer.
- [`results/real_data_check.md`](results/real_data_check.md): real-lab check of the options on EPA Fig2b and Huang 2018.
- [`results/summary_matrix.json`](results/summary_matrix.json): final matrix numbers.
- [`results/bias_study.md`](results/bias_study.md): signed-error bias and upper 95% bound check.
- [`results/long_wait_median_study.md`](results/long_wait_median_study.md): 50-seed long-wait median check, one-change suspect tests, and before/after table for the existing larger history ensemble option.
- [`results/forecast_timing.md`](results/forecast_timing.md): cold and warm forecast times before and after the fast path, the three slowest parts with shares, the 0.1% equivalence check, and the browser timing method.
- [`results/sensitivity_band_study.md`](results/sensitivity_band_study.md): low/high middle answer across settings as a spread (not a probability); it did not beat the 90% interval.
- [`results/all_five_misses.md`](results/all_five_misses.md): split of the 19 all-five misses (noise 11, flowing use 6, sealed outer 2, wall 0, batch 0).
- [`results/noise_case_study.md`](results/noise_case_study.md), [`results/flow_case_study.md`](results/flow_case_study.md), [`results/flow_ramp_study.md`](results/flow_ramp_study.md), [`results/wall_uncertainty_option_0.80-1.25.md`](results/wall_uncertainty_option_0.80-1.25.md), [`results/large_ensemble_option.md`](results/large_ensemble_option.md): option studies.
- [`results/benchmark_v2_analysis.md`](results/benchmark_v2_analysis.md), [`results/epa_validation_audit.md`](results/epa_validation_audit.md), [`results/independent_huang2018.md`](results/independent_huang2018.md): benchmark and validation checks.
- [`submission/limitations_register.md`](submission/limitations_register.md): full limitation register.
- Physics and data: Haupert et al. (2023), ACS ES&T Water, doi:10.1021/acsestwater.3c00040; US EPA sorption dataset, doi:10.23719/1528322.
