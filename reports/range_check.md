# Range check

- Added the `HOW SOLID IS THIS RANGE?` button next to the Field result. It runs the same file three times with one setting changed and shows forecast ranges at day 300 in µg/L: `As set`, `Sample wait 24 h more`, and `Detection limit doubled`.
- 20,000-row file: ranges 152.9–153.0, 192.9–195.6 and 152.9–153.0 µg/L. The range moves from 152.9 to 195.6 µg/L, and one of these crosses the 5 µg/L test limit.
- Example file: ranges 0.2641–2.984, 0.2726–3.286 and 0.2641–2.984 µg/L. The range moves from 0.2641 to 3.286 µg/L, and all three stay under the test limit.
- The base run, its numbers and its messages are unchanged. The table is extra.
- Progress text `Working. 1 of 3.` and so on is shown, with `CANCEL`. On a 20,000-row file the line `This check runs the file three times and takes about 30 s.` shows before it starts.
- `COPY THIS CHECK` copies the table as text.
- Full suite: 582 passed, 2 xfailed, 1 warning.

Steps a person must check by hand:
- Click the button on a finished Field run at 390 and 1280 and confirm no sideways scroll.
- Confirm a keyboard user can reach the button, the table and the copy button.
- Confirm the base result line does not change after the check.