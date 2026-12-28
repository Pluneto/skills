# Output

- Times are printed as `h:mm`, such as `0:05` or `112:30`. Money is printed as `1234.50`, without a sign for euro.
- Columns are separated by two spaces and not padded. Empty columns are left out.
- Sorting by name or code ignores capitals.
- Messages about problems go to stderr as `shoptime: <message>`.
- Files for the tax adviser are separated by semicolons, have a first line with the names of the columns, and have a
  comma in numbers: `1234,50`. Text with a semicolon or a quote in it is quoted the way CSV does it.

Exit codes: 0 done, 1 refused, 2 wrong command line. Codes above 2 have a meaning of their own in some commands.
`import` exits 3 when it rejected rows. They are in `<FILE>.rejected` with the reason.
