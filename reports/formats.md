# Lab export formats

- Decimal comma or point, `;` or tab separators, a leading byte-order mark, and ISO, day-first, dotted or `4 Mar 2019` dates are accepted.
- Ambiguous dates stop with `This file has dates that could be day first or month first. Tell us which one, then try again.` and list the first three such rows.
- A read line is returned, for example `Read 2 rows. Decimal comma. Day first dates.`
- Plain `2019-03-04,1.25` files are unchanged.
- Full suite: 593 passed, 2 xfailed, 1 warning.