# Fit set for RUN MANY FILES

These files are field data (day, value, stagnation hours) for the RUN MANY FILES table.
They are all in micrograms per litre (µg/L), with the federal benzene limit of 5 µg/L.

Run them with:

    .venv/bin/python scripts/run_many_files_fit.py

Expected results:

- `fit-01-clean-24rows.csv` - 24 rows, 8-hour stagnation, one test per day. Clean.
- `fit-02-clean-30rows.csv` - 30 rows, 8-hour stagnation, one test per day. Clean.
- `fit-03-clean-40rows.txt` - 40 rows, 8-hour stagnation, one test per day. Clean.
- `fit-04-clean-2000rows.csv` - 2,000 short tests inside the 57-day window. Clean.
- `fit-05-warning-shuffled.csv` - 30 rows. The measured values are the model's own
  truth values, but assigned to the wrong days, so no modelled history fits them.
  Warning: Model mismatch.
- `fit-06-would-not-load-empty.txt` - an empty file. Would not load:
  "The field data file is empty."

Summary line:

    6 files read. 4 clean, 1 with a warning, 1 would not load.
