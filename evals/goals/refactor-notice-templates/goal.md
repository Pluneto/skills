We print notices for our tenants with this package. Two things please.

First, it is too slow. The yearly statement has a template of about 300 lines and the tenant list has 60 columns, and 5,000 notices take minutes. With `render_all` that should take less than 10 seconds on a normal laptop. The text may not change by a single character, the print shop compares it with last year's. `docs/syntax.md` lists all the rules, also the odd ones, and people use every one of them.

Second, we need lists, for example all open repairs of a flat:

    {{#each repairs}}
    - {{date}}: {{what|no description}}
    {{else}}
    Nothing is open.
    {{/each}}

- The field holds a list of records. Inside, a name is looked up in the item first, then in what is around it. `{{number}}` counts the items from 1, unless the item has a field with that name.
- `{{else}}` is optional and is used when the list is empty or there is no such field.
- `{{#each}}` and `{{#if}}` can stand inside each other at any depth. An empty list counts as no in `{{#if}}`.
- All rules in `docs/syntax.md` hold for the lines inside, and mistakes with `{{#each}}` are reported in the same way as mistakes with `{{#if}}`.
- Lists don't fit in a CSV file, so the command line should also take a `.json` file with a list of records.

The functions and the command keep their names and arguments. Add tests and describe the lists in `docs/syntax.md`.
