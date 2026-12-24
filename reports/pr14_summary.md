# PR #14 in plain words

One page for Snow. The branch has 170 commits since `main`. This page groups them by what a user sees.

## Five-minute review checklist

1. Run the example: press **TRY AN EXAMPLE**, then **Recompute**. Expect a day-300 forecast of 0.027-0.288 µg/L and next test "flush on day 294, 3 d stagnation".
2. Run the self-check: open **Help**, press **Check this copy**. Expect 4 of 4 pass.
3. Try a bad Field file: load a CSV with a bad row. Expect **Data problems** lists it and **FIX THIS ROW** works.
4. Save and move data: save a case, rename it, export all cases, make a backup, restore it.
5. Check a phone width: open the app at 390 px. Expect no sideways scroll and a working **Menu** button.

## User-facing changes

- **Start files and offline kit.** Adds Mac and Windows start files and a no-terminal lab kit. Test: double-click the start file in the project folder.
- **First-run guide.** A four-step panel walks through the Field workflow. Test: open Field scenario and press the guide buttons.
- **Built-in example data.** **TRY AN EXAMPLE** loads 40 made-up rows. Test: press it and read the notice "This is example data."
- **Field data check.** A read-only block checks the data before a run. Test: load any Field file and read the check.
- **Data problems.** Lists bad rows and offers **FIX THIS ROW**. Test: load a file with a bad row.
- **Detection limit units and mixed limits.** Field limits can be µg/L or mg/L, and a file can carry its own per-row limit. Test: load `examples/mixed_limits.csv`.
- **Sample wait hours and sample wait check.** Wait can be 1-2000 hours, with a check across several waits. Test: set 168 hours and run the check.
- **Field file formats, decimals, dates, large files.** CSV, TXT and XLSX; comma or point decimals; several date forms; up to 20,000 rows. Test: load a CSV, then an XLSX.
- **Hand-added rows and row editing.** Add rows by hand and edit a value without a file. Test: use **Add row** and edit a cell.
- **Saved case search, notes, rename, sort and filter.** The All cases table can be searched, sorted, filtered and renamed. Test: open **All cases** and try each control.
- **Save and open one case file.** Share one case as a file. Test: **SAVE CASE FILE**, then **OPEN CASE FILE**.
- **Backup and restore all cases.** Move every saved case to another computer. Test: **SAVE A BACKUP**, then **RESTORE FROM A BACKUP**.
- **Reports.** One self-contained report file, a report pack for ticked cases, an A4 print report, a methods note, a limits panel and a plain "what this means" block. Test: save one case and print it.
- **Result chart and compare with last saved run.** A small chart and a line comparing this run with the last saved one. Test: run twice and read the line.
- **Keep last run on screen.** The last run stays after close or refresh. Test: close and reopen the app.
- **Range check.** **HOW SOLID IS THIS RANGE?** repeats the file with one setting changed; the check travels with the case. Test: press the button on a finished run.
- **Mismatch warning and model limit line.** The warning names the day that fired; every run shows the model limit. Test: run the example and read the warnings.
- **Custom investigation safety.** Bad inputs are refused with clear messages; option switches stay off by default; cautious mode and flow blocks are warned. Test: enter a wall out of range and try to run.
- **Help in the app.** Quick guide, glossary, What is new, Check this copy and a Compare view. Test: open **Help** and try each.
- **Accessibility and phone layout.** Full keyboard use, screen-reader announcements, display options, no sideways scroll at 390 px. Test: use only Tab and a screen reader.
- **Speed and long runs.** Fast forecast path, working seconds and **CANCEL** for long runs. Test: run a 5,000-row file.

## What could go wrong

Science code that changed:
- The mismatch test now uses the largest single-point miss, with threshold 2.558. It gives about 1% false alarms on clean data.
- Custom inputs that are out of range or unconfirmed are refused instead of run.
- Field files with detection-limit headers in mg/L are refused with a conversion message.
- The option switches (wall uncertainty, adaptive noise, larger ensemble, flow mixture, flow ramp) stay off by default.

What stays the same:
- The physics model and the forecasts for clean cases. The example still gives 0.027-0.288 µg/L, EPA Fig2a 1.64-5.58 mg/L and the sample 3.16-5.50 µg/L.
- **Check this copy** still shows 4 of 4 pass.
- Full test suite: 650 passed, 2 xfailed, 1 warning.

If the mismatch warning shows on a case that should be clean, report the numbers. Do not change the threshold.
