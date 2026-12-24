# Narrow width

Measured with a real iframe viewport (not simulated body width).

| Panel | 390 px reading | 1280 px reading | Result |
| --- | --- | --- | --- |
| Field | 390 | 1280 | pass |
| Result | 390 | 1280 | pass |
| Range check table open | 390 | 1280 | pass |
| Data check | 390 | 1280 | pass |
| Data problems | 390 | 1280 | pass |
| All cases | 390 | 1280 | pass |
| Saved cases | 390 | 1280 | pass |
| Limits | 390 | 1280 | pass |
| Display | 390 | 1280 | pass |
| Help | 390 | 1280 | pass |
| Print page | 390 | 1280 | pass |

- Fixed widths above 390 px in `web/css/*.css` were changed to `min(100%, Npx)`. The print page sheet uses `max-width: 21cm; width: 100%`. Long words and numbers wrap, and wide tables scroll inside their own box.
- Tests in `tests/test_narrow_width.py` pass: 11 passed.
- Screenshots: `screenshots/result_range_check_390.png` (app shell at current tab width), `screenshots/print_page.png`.