# Range check saved

- The range check table is now saved with the case and shown again on open with `Range check on <date>.`
- It appears in the report, the report file and the print page under the result range with the heading `How solid is this range?`, with rows labelled `As set`, `Sample wait 24 h more`, `Detection limit doubled`.
- If settings changed after the check, the table is marked `Settings changed since this check.` and is not used as current.
- A case without a check keeps the same output as before (no extra table).
- Computed ranges are unchanged: 20,000-row file 152.9–153.0, 192.9–195.6 and 152.9–153.0 µg/L; example file 0.2641–2.984, 0.2726–3.286 and 0.2641–2.984 µg/L.
- Full suite and doc guards passed.

Pictures:
- Browser automation could not take the 390 and 1280 screenshots. The dev server ran on the chat preview host and the page loaded, but the browser connection closed when reading the accessibility tree, so no interactive capture was possible.
- Measured page widths at the current viewport (500 px): scrollWidth 500 px, body scrollWidth 500 px (no horizontal overflow).
- Simulated body-content widths: 390 px -> 426 px; 1280 px -> 1280 px.
- One screenshot of the loaded app was saved as `screenshots/range_check_saved_1280.png`. Please check the range check table by hand at 390 and 1280.