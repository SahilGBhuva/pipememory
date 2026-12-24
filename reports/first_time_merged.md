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
- The top bar shows ten buttons in one row; on a phone they wrap into four rows. (fixed: buttons behind Menu, 56 px bar)
- `HOW SOLID IS THIS RANGE?` needs a click before its table appears. (fixed: a saved range check now shows its table without a click)
- `Saved cases` and `All cases` need a saved case first; a brand-new user sees nothing until then. (not fixed: by design, and the first-run guide points to saving)
- `mg/L` is a second unit in the Detection limits panel; a new user may not know when to use it. (not fixed: documented in Help and `docs/Using PipeMemory.md`)
- `Print` opens the browser print dialog with no on-page preview. (not fixed: standard browser behavior)

## Fixes

1. Before: the field run button and its loading notes said `Recompute`; now: they say `Run analysis` to match Help and the first-run guide.
2. Before: `WHAT THIS MEANS` said `The plan waits N days before the first check`; now: it says `The plan's first check is on day N`.
3. Before: the example toast said `then Run`; now: it says `then Run analysis`.
4. Before: the phone top bar wrapped into four rows; now: the action buttons sit behind one `Menu` button, the mode tabs stay in one row, and the bar is 56 px tall. The page also sets `overflow-x: hidden` on `html` and `body`.
5. Before: a saved range check only showed its table after a click; now: `renderRangeCheck()` runs when the case is opened, so the table appears at once while the button still runs a new check.

## Width check at 390 px

- `document.documentElement.scrollWidth`: 390
- `window.innerWidth`: 390
- `CLEAR LAST RUN` button right edge: 378 (inside the screen)

## Pictures (each a different file and size)

- `screenshots/fix-open-390.png` — 4658795 bytes (open screen)
- `screenshots/fix-whatthismeans-390.png` — 3802068 bytes (example result with WHAT THIS MEANS)
- `screenshots/fix-rangecheck-390.png` — 380627 bytes (range check table)
- `screenshots/fix-topbar-390.png` — 553881 bytes (phone top bar)
- `screenshots/fix-topbar-scrolled-390.png` — 392793 bytes (phone top bar with menu open)
- `screenshots/fix-print-390.png` — 260032 bytes (print page)