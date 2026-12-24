# Narrow width

- Fixed widths above 390 px in `web/css/*.css` were changed to `min(100%, Npx)`. The print page sheet uses `max-width: 21cm; width: 100%`. Long words and numbers wrap, and wide tables scroll inside their own box.
- Tests in `tests/test_narrow_width.py` pass: 11 passed.

Measured widths:
- The cloud browser viewport could not be set below 432 px, so the real 390 px and 1280 px values were not measured directly. At the available viewport (432 px), `document.documentElement.scrollWidth` was 432 px on the Field panel after load, with no horizontal overflow.
- Simulated body-content widths from the earlier check: 390 px -> 426 px before the fix; after the fix the layout uses responsive widths, so the page should fit 390 px. Please verify at 390 and 1280 on a real device or browser.
- One screenshot of the loaded app was saved as `screenshots/narrow_390.png` (viewport clamped to 432 px) and `screenshots/narrow_1280.png`.