# Docs pass

## Version

- Old version: `0.1` in `webapp/service.py` (`APP_VERSION`).
- New version: `0.2` in `webapp/service.py` (`APP_VERSION`). It remains the one version assignment in the app code. `/api/meta`, `/api/selfcheck`, the methods note, the print report footer, the README, `webapp/casefile.py` wording and the saved example case use it.

## What changed

- `README.md`:
  - Added **Start here**: what the tool does, the five-step first answer in Field scenario with **TRY AN EXAMPLE**, and the four main panels (**EPA lab evidence**, **Field scenario**, **Custom investigation**, **All cases**).
  - Renamed the old first-answer section to **EPA lab example** and kept its real EPA walkthrough.
  - Added **Run speed**: normal forecast time, 5,000-row Field run and wait check times, the working line and **CANCEL**, `PIPEMEMORY_DEBUG_TIMING`, and the slow-path comparison switch.
  - Expanded **Field scenario** for **Your first run**, **TRY AN EXAMPLE**, the Field data file and **Data check**, **Data warnings**, **Data problems** with **FIX THIS ROW** and **EXPORT PROBLEM ROWS**, the **Detection limits** panel and **Unit** select (`µg/L` or `mg/L`), the Field table, row edits with **UNDO**, and the flush-log confirmation.
  - Added **Case files, saved cases and All cases** for **Save case**, **Open case**, saved cards, **SAVE CASE FILE**, **OPEN CASE FILE**, **All cases** sort/filter/export, **SAVE REPORT PACK**, **Run all saved cases** and **Import cases**.
  - Added **Display options**, **Help and glossary** (nine **Words used here** terms and `?` links), the **Methods note** and **SAVE REPORT FILE** paragraphs, and the live **Sample wait check** description.
  - Renamed the finite-difference validation study to **Sample wait check validation** and fixed the cross-reference under **Honest limits**.
  - Updated the version in the **Check this copy** text from `0.1` to `0.2`.
  - Linked `docs/Using PipeMemory.md` from the new-user section and the Help section.
- `docs/Using PipeMemory.md` (new): what the tool does, first run and example data, run speed, the Field table and Field file rules, limits and units, **Detection limits** unit choice, **Sample wait check**, cases and case files, the **All cases** table with sort/filter/export, **Report pack**, report file and methods note, **Limits**, **Data check** / **Data warnings** / **Data problems**, **Display options**, Help/glossary/`?` links, and what the tool cannot do.
- `web/app.html`: added a Help paragraph linking `/docs/Using%20PipeMemory.md` in a new tab, naming first run and **TRY AN EXAMPLE**, run speed, Field table, limit units, case files, All cases, report pack, Data problems, display options and limits. The link is local.
- `app.py`: added a local `GET /docs/Using PipeMemory.md` route that serves the Markdown page as plain text.
- `webapp/service.py`: bumped `APP_VERSION` from `0.1` to `0.2`.
- `webapp/casefile.py`: updated the version error example from `0.1` to `0.2`.
- `results/lab-a-to-lab-b-custom-case.json`: updated its saved `version` field from `0.1` to `0.2` so the saved example matches the app version test.
- `CHANGELOG.md`: added one new top section, `## Version 0.2 — docs and release notes`, with one line naming run speed, Field limit units, case files, All cases sort/filter/export/report pack, **Your first run** and **TRY AN EXAMPLE**, the glossary and `?` links, **Data problems**, display options, and `docs/Using PipeMemory.md`; it states **541 passed, 2 xfailed, 1 warning**, no new dependency and no outside request, and names the **What is new** panel. The older topic sections stay in place.
- Methods note: checked against the app. Its text already covers version, data source, file name, number of points, Field file check rows and read time, rows used by the sample wait check, sample wait, Field detection limit unit, forecast day, settings on/blocked, and the simulated forecast range. Only the version changed through `APP_VERSION`.
- Tests:
  - Added exactly three tests in `tests/test_offline.py`: version string in one place and current, `docs/Using PipeMemory.md` linked from README and Help and served locally, and every picture named in the Markdown docs exists (plus Help `<img>` files). Added `docs/Using PipeMemory.md` to the no-hard-count doc guard list.
  - Updated existing version expectations in `tests/test_limit_units.py`, `tests/test_custom_mode.py` and the version-dependent methods-note/report hashes in `tests/test_run_speed.py` and `tests/test_limit_units.py`.
  - Updated existing changelog checks to read the cumulative feature bullet that starts **Add sorting and filters** now that a new top release section exists.
  - No new dependency and no outside request were added.

## Picture and file check

- Every Markdown image reference (5 total) exists and is non-empty: four in `docs/QUICK-GUIDE.md` under `docs/images/` and one in `results/summary.md`. The four quick-guide pictures still match their captions and steps, and Help serves the same four local PNGs from `web/img/help/`.
- All relative file links in the Markdown docs resolve; there are no missing local link targets.
- Fixed one broken relative image path in `results/summary.md`: `screenshots/custom-sigma-checkbox.png` became `../screenshots/custom-sigma-checkbox.png`. The PNG exists at `screenshots/custom-sigma-checkbox.png` and shows the lab-noise checkbox text cited in that report.
- Removed references: **none**. No picture or file named by the docs was gone.

## Checks

- Full suite: **541 passed, 2 xfailed, 1 warning in 187.22 s**, exit 0.
- Doc-guard tests (`tests/test_offline.py -k 'lab_kit_and_readme_install_note or docs_have_no_hard_test_count_or_sha'`): **2 passed, 8 deselected, 1 warning**, exit 0.
- `node --check` passed for all `web/js/*.js`; `git diff --check` clean.

## Notes

- `~/PersonalBrain` is still missing (`$HOME/PersonalBrain/06-System/System-Map.md` absent), so no vault writes were made.
