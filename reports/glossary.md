# Words used here glossary

## What changed

- Added a **Words used here** section inside the existing Help panel, below the current help text and pictures (`#glossary` after `.help-figures`), with a `<dl>` of nine terms in the requested order: `detection limit`, `budget`, `sample wait check`, `sigma`, `stagnation`, `forecast day`, `ensemble`, `case`, and `data check`. Each term has three short sentences using the meanings the app already applies, for example non-detect below the limit is not zero, the default sigma is 0.15 with a 0.142 floor, and the default ensemble is 300 × 90.
- Added a small `?` link after each of the six visible Field table labels (`flush day`, `stagnation`, `sampled`, `µg/L`, `DL`, `source`) and after each of the two Detection limits panel labels (`Detection limits` and `Unit`). The screen reader name is `What is <term>?`, for example `What is detection limit?` for `DL`, `Detection limits` and `Unit`, `What is stagnation?` for `stagnation`, and the label term for the other words.
- Each link is a real `<a>` with `href="#glossary-…"` and `data-glossary-target`. Pressing it with Enter cancels the hash jump, opens Help and moves keyboard focus to the matching word or term in the glossary. The word targets (`flush day`, `sampled`, `µg/L`, `Unit`, `source`) and term targets have `tabindex="-1"` and a visible focus outline.
- For table headers, the label text moves to a `<span>` with the same `fi-h-*` id so existing `aria-labelledby` names stay identical, and the `<th>` keeps the exact label as its `aria-label`. The `?` link sits outside the Unit `<label>` and after it as a sibling, so clicking the Unit label still focuses its select. The panel's `Detection limits` label and `aria-labelledby` id are unchanged.
- The glossary is part of Help only. It adds no setting, writes nothing to local storage, starts no request or run, and does not change any result, number, limit, methods note, report or other shown wording.
- Files changed: `web/js/glossary.js` (new), `web/js/app.js`, `web/app.html`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_glossary.py` (new), `reports/glossary.md`, `screenshots/glossary-help-1280.png`, `screenshots/glossary-help-390.png`.
- The new module `web/js/glossary.js` has no import, dependency, fetch or outside URL. `web/js/app.js` decorates the Field table and Detection limits panel after each Field render and wires all `.glossary-link` presses to the existing Help dialog.
- Added a small phone-width rule so the Help header actions wrap inside the dialog at 390 px instead of clipping the `SHOW YOUR FIRST RUN` button. Existing Help text, ten steps, four pictures, controls and order are unchanged.
- Existing features remain unchanged: data check, add and edit rows, long files, working line and CANCEL, wait check, limit units, first-run guide, All cases with sort, filter, export and report pack, charts, methods note, print report and report file, display options, accessibility names and `/selfcheck`.

## Tests

- New `tests/test_glossary.py`:
  1. Node checks of the pure glossary module: title, all nine terms in order, all eight link definitions (visible label, screen reader term, target id, selector), `What is <term>?` names and hrefs, exact target existence, and a fake-document click test showing that a link press cancels the hash jump and calls Help with its target word while ordinary clicks are ignored.
  2. Markup, CSS, wiring and changelog checks: glossary section below the existing Help text, all nine definitions with two or three sentences and existing meanings, every focusable target word matching the link name, label text and `tabindex`, unchanged Help intro, ten steps, four local pictures and picture order, unchanged Field table and Detection limits label/note source strings, app decoration and Help-open wiring, sibling placement outside the Unit label, local-only module guards, scaled link/large-text/high-contrast/390 CSS rules, and the newest changelog entry with older first-bullet words kept.
- Full suite: **532 passed, 2 xfailed, 1 warning in 187.28s**, exit 0.
- Doc-guard tests (`lab_kit_and_readme_install_note` and `docs_have_no_hard_test_count_or_sha`): **2 passed, 5 deselected**.

## Browser check

Headless Chromium against the local server on port 8775 at **1280 × 900** and **390 × 844**, keyboard only. The intro was dismissed with Escape; mode, link and display controls were focused and activated with Enter or Space; the Unit label was clicked only to confirm it still focuses its select.

- At both widths: Field table shows six decorated headers with exact labels and six `?` links; Detection limits shows two `?` links, both siblings right after their labels; no link sits inside a label; Unit label click focuses `#field-dl-unit`.
- Every one of the eight `?` links names the right term, accepts keyboard Enter, opens Help, and moves `document.activeElement` to the matching glossary word (`glossary-word-*` or `glossary-*`) inside Help. Escape closes Help and returns focus to `#btn-help` as before. Opening all eight links made no request and left local storage unchanged.
- Help contains the original heading, intro, ten steps, four loaded pictures and all nine glossary terms in order under `Words used here`.
- Larger text and high contrast were switched on with Space: the `?` link boxes grew past 20.5 px, links still opened Help at the right word, and neither the page nor Help scrolled sideways. `RESET DISPLAY` restored both off.
- Page width stayed 1280/1280 and 390/390, the Help body and header had no sideways scroll, and the Help dialog stayed inside the viewport. Zero outside requests, zero page errors, zero console errors.

## Pictures

- `screenshots/glossary-help-1280.png` — Help open at 1280 px with the **Words used here** section in view and focus on `detection limit` after pressing its `?` link.
- `screenshots/glossary-help-390.png` — Help open at 390 px with the wrapped Help header and the glossary heading, detection limit entry and following entries in view.

## Notes

- The glossary link mapping is deliberate: `flush day` and `sampled` open the `stagnation` entry, which explains them; `µg/L` and `Unit` open the `detection limit` entry, which explains the unit choices; `DL` and `Detection limits` open the `detection limit` term; and `source` opens the `case` entry, which explains the source column. `stagnation` opens its own term.
- `~/PersonalBrain` is still missing (`$HOME/PersonalBrain/06-System/System-Map.md` absent), so no vault writes were made and the personal-brain recall tool is unavailable.
