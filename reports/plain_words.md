# Plain-words "WHAT THIS MEANS" block

Added a plain-words paragraph under the result and in the report, report pack and print page.

Example paragraph (example data): On day 300 the middle estimate is 0.057 µg/L. The true value is likely between 0.027 and 0.288 µg/L. The chance of going above the limit is under 1 in 100. The plan waits 294 days before the first check.

Chance of 0.01 or less is written as "under 1 in 100". Days are whole numbers. No more than three decimal places. A saved range check adds: "If the settings change, the range moves to 0.265 to 2.98 µg/L on the first setting."

Backend helper `_plain_meaning(r, range_check=None)` in webapp/service.py; frontend `plainMeaning()` in web/js/app.js.

Tests: 605 passed, 2 xfailed, 1 warning. Screenshots: screenshots/plain-words-390.png, screenshots/plain-words-1280.png.