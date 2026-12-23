# Slow items from the first-run walk

Date: 2026-12-23
Version: 0.2
Branch: `freebuff/real-data-safety-fixes`

This report covers the five `slow` items from [first_run_walk.md](first_run_walk.md). Each fix is small. No new panel, setting or file format was added, no printed figure changed, and no new dependency was added.

## 1. Limits wording now matches Field

**Old wording**

- `It fits the sampled values and gives a day when the forecast reaches the limit, with the range it reports.`
- `The samples are from the same water and the same method.`
- `The flow and mixing do not change in a way the samples do not show.`
- `The second and third samples are honest repeats.`
- `It cannot tell you anything about a sample taken from another place or by another method.`
- `It cannot tell you anything when there are fewer than 6 points.`
- `It cannot tell you anything about the cause of a change.`
- `It cannot tell you anything outside the range it reports.`
- `A day or value that sits near a limit needs more samples before a decision. The data warnings under the results say when the data is thin.`

**New wording** (same in the panel, copy text and `/api/limits/print`)

- `It reads the Field rows and shows the day forecast range in µg/L for the chosen forecast day and sample wait. It also ranks the next test to run and explains why.`
- `The rows are from the same water and use the same lab method.`
- `Flow and mixing do not change in a way the Field rows do not show.`
- `The detection limit on each row is correct. A result below the detection limit is a non-detect, not zero.`
- `The Field table is complete and the flush log is confirmed when you tick the flush log box.`
- `It cannot tell you about a sample from another place or another lab method.`
- `It cannot tell you anything when there are fewer than 6 points.`
- `It cannot tell you the cause of a change in the day forecast range.`
- `It cannot tell you the true benzene level outside the day forecast range in µg/L.`
- `A day forecast range, a sample wait or a value near the detection limit needs more samples before a decision. The Data warnings under the Field table say when the data is thin.`

The words now match Field: `Field rows`, `Field table`, `day forecast range`, `next test`, `sample wait`, `detection limit`, `flush log`, `Data warnings` and `µg/L`.

**Tests**

- New: `tests/test_slow_items.py::test_limits_wording_matches_field_words_in_page_print_and_copy`
- Updated: `tests/test_limits.py` checks the same phrases in the panel, JS copy text and Python print text.

## 2. Your first run starts at `1 of 4 done`

**Old behaviour:** after choosing **Field scenario** on a fresh profile, the panel said `2 of 4 done`. Step 3 (**Set the detection limit**) and step 4 (**Run the check**) were ticked before the user did anything. The automatic preview run filled the result and counted as a run.

**New behaviour:** the panel says `1 of 4 done` at the start. Only step 3 is ticked, because the default detection limit is valid. Step 4 stays `Not done` until the user runs the check, changes a Field control or opens/restores a finished case. The automatic preview run is marked `userRan: false` and does not tick step 4.

**Tests**

- New: `tests/test_slow_items.py::test_first_run_starts_at_one_of_four_after_field_auto_preview`
- Existing: `tests/test_first_run.py` still checks real state ticks and the four step buttons.

## 3. Every panel returns focus to the control that opened it

**Old behaviour:** a glossary `?` link opened Help at the matching word, but closing Help put focus back on the header **Help** button (`#btn-help`), not on the `?` link. Save case, Compare, Limits, Saved cases, Import cases and All cases already returned focus to their openers; Save case and Compare now keep an explicit opener too.

**New behaviour:**

| Opened from | Focus after close |
|---|---|
| Glossary `?` link, for example `What is stagnation?` | The same `?` link |
| Header **Help** | Header **Help** |
| **Limits** link inside Help | That **Limits** link inside Help |
| Footer **Limits** link | Footer **Limits** link |
| **Save case** | **Save case** |
| **Compare** | **Compare** |
| Header **Saved cases** | **Saved cases** |
| Header **Import cases** CSV picker | **Import cases** |
| **All cases** button inside Saved cases | **All cases** button |

`wireGlossary` now passes the clicked link as the opener. `helpOpener`, `saveOpener` and `compareOpener` keep the exact control, and Help, Save case and Compare return focus to it on close.

**Tests**

- New: `tests/test_slow_items.py::test_three_panels_return_focus_to_their_own_opener` covers three different panels: Help (from a `?` link), Limits (from the footer link and the Help link) and Saved cases (from the header Saved cases button and the Import cases CSV picker).
- Updated: `tests/test_glossary.py` and `tests/test_keyboard_and_screen_reader.py` check the opener wiring.
- Existing: `tests/test_limits.py` checks Limits focus return; `tests/test_first_run_walk_fixes.py` and `tests/test_import_cases.py` check Saved cases and Import cases focus; `tests/test_all_cases.py` checks All cases focus.

## 4. Saving a case note keeps focus on the saved note

**Old behaviour:** **EDIT NOTE** opened the note field in the card. Pressing **Save note** or Enter redrew the list and removed the field. Focus dropped to the page body/list.

**New behaviour:** after save, focus moves to the saved note (`span.import-case-note`, with `tabindex="-1"`). If the note is empty or the search filter hides the card, focus goes to that card's **EDIT NOTE** button, or to the saved list itself. Focus never falls to the page body.

**Tests**

- New: `tests/test_slow_items.py::test_saving_a_case_note_focuses_the_saved_note`
- Updated: `tests/test_case_search.py::test_saved_case_search_edit_note_export_and_filtered_run_all` now checks focus lands on the saved note.

## 5. Saved cases panel title

**Old wording:** the panel heading was `Import cases` even when opened from the header **Saved cases** button or after a CSV import.

**New wording:** the panel heading is `Saved cases` (`#cases-import-h`). The header **Import cases** button and its title `Import saved cases from an Export all cases CSV file` stay only for the CSV picker. **Saved cases** on this device stays the list subheading. Help says that **Saved cases** opens the **Saved cases** panel and **Import cases** is only the CSV picker. README and `docs/Using PipeMemory.md` use the same split.

**Tests**

- New: `tests/test_slow_items.py::test_saved_cases_panel_title_and_import_cases_picker_wording`
- Updated: Help text in `web/app.html` and docs checks.

## Keyboard and accessibility check

Checked at 390×844 and 1280×900 with keyboard events only (focus on the control, then Enter/Escape, and Tab inside Help). No mouse input. Fresh profile state for the first-run check: app storage cleared, welcome dismissed, no saved cases, no last run and no first-run preference. No sideways scroll at either width (document and body `scrollWidth` stayed within the viewport).

- **First-run start:** observed `1 of 4 done`; accessibility tree said `Load a data file Not done`, `Check the data Not done`, `Set the detection limit Done`, `Run the check Not done`.
- **Limits:** dialog named `Limits`; accessibility tree showed the new words, including `It reads the Field rows and shows the day forecast range in µg/L...`, `detection limit`, `Field table` and `The Data warnings under the Field table say when the data is thin.` Escape from Limits returned focus to `#limits-link-help`; Escape from Help returned focus to `#btn-help`.
- **Glossary `?` link:** Enter opened Help at `stagnation`; Escape returned focus to the same link (`What is stagnation?`).
- **Save case and Compare:** Enter opened each dialog; Escape returned focus to `#btn-save-case` and `#btn-compare`.
- **Saved cases panel:** accessibility tree named the dialog and heading `Saved cases`, with heading `Saved cases on this device (0)`. Escape returned focus to `#btn-saved-cases`.
- **Saved note:** Enter on **EDIT NOTE**, typed `keyboard note`, Enter saved it. Focus landed on `span.import-case-note` with text `keyboard note`; the tree showed the note inside the saved card. Escape closed the panel back to `#btn-saved-cases`.
- **All cases chain:** Enter opened the dialog `All cases`; Escape returned focus to `#btn-all-cases`; Escape closed Saved cases back to `#btn-saved-cases`.
- **Gap:** no speech screen reader is installed in this VM. I checked the Chromium accessibility tree and live region instead; a spoken check is still needed if one is available.

## Test result

- Focused slow-item, limits, glossary, first-run, keyboard, import, search and walk-fix tests: `24 passed, 1 warning`.
- Full suite: `569 passed, 2 xfailed, 1 warning in 395.42s`.
- Doc-guard tests (`tests/test_offline.py tests/test_whats_new.py`): `14 passed, 1 warning in 3.08s`.
