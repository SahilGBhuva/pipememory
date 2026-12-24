# Bad field data files

Every bad file gives a plain message and does not crash the app. After each bad file, a good file still loads.

Cases and messages:
- Empty file: `The field data file is empty.`
- Header only: `The field data file has a header but no measurements.`
- One data row: loads; `Fewer than 6 measurement points: 1 found.`
- Same day 30 times: loads; `Day 1 is listed 30 times.`
- `NaN` or `inf`: `Line 2: value must be a finite number.`
- `n/a`: `Line 2: value 'n/a' is not a number, ND or <DL.`
- Blank cell: accepted as a non-detect (ND).
- Negative or zero values: loads; `Value -1 µg/L on day 1 is zero or below zero; the run uses 0 µg/L.` and `Value 0 µg/L on day 2 is zero or below zero.`
- Short row: loads; the missing value is read as ND.
- 30,000 rows: loads the first 20,000; `This file is long. The tool reads the first 20,000 rows.`
- Over 900 kB: `The field data file is too large (limit 900 kB).` or `Invalid input. text: String should have at most 900000 characters.`
- Random bytes or a `.png` renamed to `.csv`: `Line 1: the header must include day, value (optional: stagnation_hours, detection_limit).`
- `.xlsx` with no data sheet: `This file is not a real .xlsx file. Save the sheet again as .xlsx and try again.`
- `.xlsx` that is not an Excel file: `This file is not a real .xlsx file. Save the sheet again as .xlsx and try again.`
- Tab file with trailing blank lines and Windows line endings: loads.

Fixed the Field file check so tab-separated files are accepted. No other dead files were found in `web/js/`, `web/css/` or `reports/`.