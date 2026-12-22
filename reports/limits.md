# Limits

## What changed

- Added a **Limits** panel opened in the page, not a new page and with no outside request. A `Limits` link sits in the footer and in the **Help** header area. Both links open the same panel, and focus returns to the link that opened it.
- The panel has short fixed-text sections in plain words: **What the tool does**, **What it assumes**, **What it cannot tell you** and **When to look again**. It makes no claim about water, health or safety. The only digit in the panel is the fixed `6` in `fewer than 6 points`. The panel reads no case and computes no number, so the same text shows with no result on screen.
- Added `PRINT LIMITS` and `COPY LIMITS` buttons in the panel, plus a `CLOSE` button in the header. `Esc`, `CLOSE` and a backdrop click close the panel and return focus to the opening link.
- `PRINT LIMITS` uses the same print path as the report: it opens a blank tab, fetches a local self-contained HTML page, writes it to the tab, focuses it, and lets that page call `window.print()`. The new local endpoint `GET /api/limits/print` returns only the fixed limits text built by `webapp/report.py:print_limits_html`; it takes no case, state or result and contains no report sections, version, build, date or case numbers.
- `COPY LIMITS` uses the same copy behaviour as the methods note: copies the whole text as plain words, shows `COPIED` for a moment, then returns to `COPY LIMITS`; if copy is not allowed it shows a labelled read-only textarea with the whole text selected and a plain toast message.
- Keyboard and screen reader: both links are Tab-reachable, the dialog focuses on open with `aria-labelledby="limits-h"` so the title **Limits** is read, focus is trapped inside while open, and one live-region line fires on open (`Limits panel opened.`) and one on close (`Limits panel closed.`). No extra live region was added.
- Existing results, Data check, last run, Result chart, methods note, print report, saved cases, search, export, run all saved cases, sample wait check, data warnings and `/selfcheck` are unchanged. No new dependency.
- Files changed: `webapp/report.py`, `app.py`, `web/js/limits.js` (new), `web/js/app.js`, `web/app.html`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_limits.py` (new), `reports/limits.md`, `screenshots/limits_1280.png`, `screenshots/limits_390.png`.

## Test result

- New test file `tests/test_limits.py` — 3 tests, all passing:
  1. Checks the footer and Help `Limits` links, panel title, headings, fixed words, `CLOSE`, `PRINT LIMITS`, `COPY LIMITS`, hidden labelled read-only fallback, single live region, no outside URL, no claims, digits limited to the fixed `6`, a finished case's numbers absent from the panel, local-only JS, report-style print function with no case read, CSS print hiding, and the newest changelog entry.
  2. Checks the JavaScript fixed copy text equals Python `limits_plain_text()`, every fixed line is in the panel markup, `/api/limits/print` returns only the fixed limits text with print CSS and `window.print()`, and `/api/report` stays separate.
  3. Runs a Node stub of the panel controller: opens from the footer link, traps Tab/Shift+Tab, closes with `Esc` and returns focus to the footer link, opens from the Help link and closes with `CLOSE` returning focus to that link, fires exactly one open and one close announcement, copies the whole fixed text to the clipboard, shows `COPIED` then resets, shows the labelled read-only fallback on copy failure, and calls only the local print callback.
- Focused run (`test_limits.py`, `test_keyboard_and_screen_reader.py`, `test_result_chart.py`, `test_check_copy.py`, `test_whats_new.py`, `test_methods_note.py`, `test_offline.py`): all selected tests passed, exit 0.
- Full suite: **481 passed, 2 xfailed, 1 warning in 209.92s (0:03:29)**, exit 0.
- Doc-guard tests (`tests/test_offline.py -k 'lab_kit_and_readme_install_note or docs_have_no_hard_test_count_or_sha'`): **2 passed, 5 deselected, 1 warning in 1.14s**, exit 0.
- `node --check` passed on `web/js/limits.js` and `web/js/app.js`; `git diff --check` clean.

## Browser check

Headless Chromium at **1280** and **390** px with the local app and no result on screen (`/app?custom`, `PM.R() === null`):

- Both links opened the same panel and `Limits` was read from `aria-labelledby="limits-h"`; all four headings and fixed words were present, buttons read `CLOSE`, `PRINT LIMITS`, `COPY LIMITS`, and the only digit in the panel was `6`.
- Focus trap: Shift+Tab from the dialog moved to `COPY LIMITS`, Tab from `COPY LIMITS` wrapped to `CLOSE`, then `PRINT LIMITS`, then `COPY LIMITS`. `Esc` closed the panel and returned focus to `#limits-link-footer`; `CLOSE` from the Help link returned focus to `#limits-link-help` with Help still open.
- Live announcements: exactly `Limits panel opened.` on open and `Limits panel closed.` on close.
- `COPY LIMITS` copied exactly the whole fixed plain text (791 characters) to the real browser clipboard, with `COPIED` shown and the fallback hidden.
- `PRINT LIMITS` opened a local popup with only the limits text, inline print CSS, zero buttons, no report sections, and one `window.print()` call; the toast read `Limits print page opened`.
- No sideways scroll: at 1280 page/body/doc widths were 1280/1280, dialog right edge 980 and left 300; at 390 page/body/doc widths were 390/390, dialog right edge 380 and left 10; the panel body and text blocks had scroll width equal to client width. Dialog height was about 569 px at 1280 and 595 px at 390.
- Zero outside requests, zero page errors, zero console errors, zero HTTP error responses.

## Pictures

- `screenshots/limits_1280.png` — the **Limits** panel at 1280 px with the footer `Limits` link and `CLOSE`, `PRINT LIMITS` and `COPY LIMITS` buttons.
- `screenshots/limits_390.png` — the same panel at 390 px, fitted inside the phone viewport with no sideways scroll.

## Notes

- The fixed text is present in the page panel markup; `web/js/limits.js` copies the same text from the panel (with the same fixed constant as fallback), and `webapp/report.py` prints the same words. Tests compare the JS constant and the Python print text and check every fixed line is in the panel markup.
- `~/PersonalBrain` is still missing, so no vault writes were made.
