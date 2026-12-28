# notices

Fills in templates for letters and notices.

    from notices import render, render_all
    render("Dear {{name}},", {"Name": "Ann"}).text

- `render(template, record)` gives `Rendered(text, missing)`. `missing` is the list of
  fields that the record does not have, as they were typed, each once, in the order in
  which they are met.
- `render_all(template, records)` gives one `Rendered` after the other. `records` can be any
  iterable, also one that is still being filled: the next record is only read when the
  next result is asked for.
- Both raise `TemplateError` when the template has a mistake.

From the command line:

    python3 -m notices TEMPLATE DATA FOLDER

`DATA` is a `.csv` file, or a `.json` file with a list of records, which can hold lists.

It writes `0001.txt`, `0002.txt` and so on, one for each record, and prints `2 notices`. Missing
fields are reported on standard error as `0002: no field 'flat'`, and the exit code is then 1.
A mistake in the template gives exit code 2 and no files.

`docs/syntax.md` explains the templates.

Tests: `python3 -m unittest`
