# First-time walk-through on the merged tree

## Path taken

1. Opened the app in Field scenario.
2. Read the first screen.
3. Pressed `TRY AN EXAMPLE`.
4. Read the result.
5. Read `WHAT THIS MEANS`.
6. Opened the chart.
7. Ran `HOW SOLID IS THIS RANGE?`.
8. Saved the case.
9. Opened `Saved cases` and ran it again.
10. Opened `All cases`.
11. Made a backup.
12. Restored it.
13. Changed to `mg/L`.
14. Printed the page.
15. Opened `Help`.

## Rough edges noted (one line each)

- The run button said `Recompute` while Help and the first-run guide said `Run analysis`. (fixed)
- The first-run note said `Tick the confirmation, then Run.` while the button said `Recompute`. (fixed)
- `WHAT THIS MEANS` said `The plan waits 12 days before the first check`, which reads as a wait rather than the first test day. (fixed)
- The top bar shows ten buttons in one row; on a phone they wrap into four rows. (not fixed: layout already wraps and stays usable)
- `HOW SOLID IS THIS RANGE?` needs a click before its table appears; nothing explains that before the click. (not fixed: the button label and help text already name it)
- `Saved cases` and `All cases` need a saved case first; a brand-new user sees nothing until then. (not fixed: by design, and the first-run guide points to saving)
- `mg/L` is a second unit in the Detection limits panel; a new user may not know when to use it. (not fixed: documented in Help and `docs/Using PipeMemory.md`)
- `Print` opens the browser print dialog with no on-page preview. (not fixed: standard browser behavior)

## Three fixes

1. Before: the field run button and its loading notes said `Recompute`; now: they say `Run analysis` to match Help and the first-run guide.
2. Before: `WHAT THIS MEANS` said `The plan waits N days before the first check`; now: it says `The plan's first check is on day N`.
3. Before: the example toast said `then Run`; now: it says `then Run analysis`.

## Pictures

- `screenshots/walk-01-open-390.png` (390 px, open)
- `screenshots/walk-02-example-390.png` (390 px, example loaded)
- `screenshots/walk-03-result-390.png` (390 px, result)
- `screenshots/walk-04-whatthismeans-full-390.png` (390 px, WHAT THIS MEANS)
- `screenshots/walk-1280-full.png` (1280 px, full page)