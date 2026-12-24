# Lab export formats

- Decimal comma or point, `;` or tab separators, a leading byte-order mark, and ISO, day-first, dotted or `4 Mar 2019` dates are accepted.
- Ambiguous dates stop with `This file has dates that could be day first or month first. Tell us which one, then try again. First three such rows: 2, 3, 4.` and the first three such rows.
- Choose `Dates are day first` or `Dates are month first` next to the file picker and send `date_order` as `day` or `month` (or `None` when not chosen).
- A read line is returned, for example `Read 2 rows. Decimal comma.` for a numeric-day file.
- Plain `2019-03-04,1.25` files are unchanged.

Tests: `tests/test_formats.py` (12 tests): decimal comma, semicolon file, tab file, byte-order mark, `2019-03-04`, `04/03/2019` with the `day` choice, `4.3.2019`, `4 Mar 2019`, the unclear-date stop with its message and the first three rows, the read line, the plain-file hash test, and the API `date_order` of `None`.

Pictures:

![unclear dates at 390](../screenshots/formats_unclear_390.png)
![unclear dates at 1280](../screenshots/formats_unclear_1280.png)
![date choice at 390](../screenshots/formats_choice_390.png)
![date choice at 1280](../screenshots/formats_choice_1280.png)

Full suite: 593 passed, 2 xfailed, 1 warning.