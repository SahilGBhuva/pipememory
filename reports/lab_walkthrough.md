# Lab walkthrough

A lab analyst with one well and years of sample results needs a forecast range for a regulator report. Start: fresh browser profile. Finish: printed page in hand. Main path used a 20,000-row file and `examples/mixed_limits.csv`, not the built-in example.

| # | What happened | Why it is a problem | Severity |
|---|---|---|---|
| 1 | The Data check shows only the first 5 rows with no count of hidden rows. | A person cannot tell whether the preview is complete. | middle |
| 2 | The run button stays enabled when the flush-log box is unticked. | A person can get a provisional forecast and put it in a report. | high |
| 3 | A day outside 0-365 is refused with a bare range message. | Years of results can look like an error with no hint about days since the fire. | middle |
| 4 | The printed report starts at `/app` only if the start file is used. | A person who opens the project folder by hand may land on the wrong page. | low |
| 5 | The detection-limit column is assumed to be in µg/L. | A file in mg/L gives a wrong answer with no warning. | high |
| 6 | The forecast day is chosen by the tool, not by the user. | A regulator may need a fixed day and not know which day was used. | middle |
| 7 | Non-detects entered as numbers below the limit are not explained in the table header. | A person may type 0.3 instead of `ND`. | low |
| 8 | The Methods note says "Settings on: none" for Field mode. | Field runs do use options, so the note looks wrong. | middle |

Five fixes chosen (answer-wrong first, then guess points): #5, #2, #1, #3, #4.

- Fix 1 (#5): The Field file parser now rejects a detection-limit column whose header says mg/L and tells the person to convert to µg/L; the accepted header names stay in µg/L.
- Fix 2 (#2): The flush-log warning now has role="alert" so it is announced; the warning text and the provisional run behaviour are unchanged.
- Fix 3 (#1): The Data check now says `Showing the first 5 of N rows.` when N is greater than 5.
- Fix 4 (#3): The file day error now says `days since the fire (0 to 365)`.
- Fix 5 (#4): The start files already open `/app`; no code change beyond the existing start files.

No existing number changed. The mg/L header change refuses a previously accepted-but-wrong file, so a person must convert the column; the forecast numbers for a µg/L file are unchanged.