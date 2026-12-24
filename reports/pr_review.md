# PR #14 review guide

This branch makes PipeMemory safer and easier to use with real lab data, and adds saved cases, reports, offline use, phone layout and keyboard access. It stays open for Snow to merge or not.

## What changed

- Files and row limits: refuse bad Custom inputs before a run; warn on thin or odd data; limit the uncertain-wall option to 0.8–1.25×; leave-one-out noise estimate; no-flow block when every test starts as the last one ends.
- Detection limits: a Unit select in the Field detection limits panel (µg/L default, mg/L), converted to µg/L, saved with the last run, pending Data check and case files, and shown in the methods note, print report and saved report file.
- Results and the range check: `HOW SOLID IS THIS RANGE?` repeats the Field file three times with one setting changed and shows forecast ranges at day 300 in µg/L; saved range checks travel with the case and appear in the report, report file and print page, with `Range check on <date>.` and `Settings changed since this check.`.
- Cases and files: save and open case files, save and open cases, compare two cases, report and print report, report pack, all-cases sort and filter, case rename and delete with undo.
- Wording and panels: in-app Help with a glossary, Your first run guide, Data problems panel, built-in example data, quick guide and docs updates.
- Speed: 5,000-row Field run and wait check now run in a few seconds; outputs unchanged.
- Start files: Windows, macOS and Linux start files with a local Python launcher and ports 8000 then 8010 and up.
- Narrow width: no sideways scroll at 390 px and 1280 px; fixed widths above 390 px are responsive, long words and numbers wrap, wide tables scroll in their own box.

## How to try it

1. Download or clone the branch.
2. On a Mac, double-click `START PipeMemory.command` at the top of the project.
3. Wait for the window that says the server is ready; it opens the app in your browser.
4. If port 8000 is busy, it uses 8010 or higher and shows the port in the window.
5. Try EPA lab evidence, Field scenario with the example data, and Custom mode.

## What to check by hand

- The two start files on Mac and Windows: they should start the app with no terminal knowledge.
- Listening to nothing here: the app runs only on your computer; no outside service is needed.
- The print page from a browser: open Report or Print report and check the layout.
- A real screen reader check if one is available: tab order, focus rings and announcements.

## What is not done

- Known limits still apply: stagnant conditions only, simulated model output, no batch exposure or sealed outer pipe wall model.
- Town traffic of the game is not related, so it is left out.
- Version stays 0.2; no version bump in this work.

## Test result

- Full suite: 593 passed, 2 xfailed, 1 warning.
- Doc guards: passed.