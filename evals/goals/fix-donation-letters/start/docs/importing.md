# Importing

## Files

The two banks export CSV files with the columns `Date`, `Name`, `Email`, `Amount` and
`Reference`, in any order and with any capitals. One bank separates with commas, the
other with semicolons, and one of them starts the file with a byte order mark. `Email`
and `Reference` can be empty or missing altogether. A file without the other columns is
refused with exit code 2 and changes nothing.

Dates are `2025-03-31`, `31/03/2025` or `31.03.2025`.

Amounts come in English and in continental notation: `1,234.50`, `1.234,50`, `50`,
`12,50`, `€ 1.234`, `1 234,50`. A comma or point followed by one or two last digits
is the decimal mark, every other one separates thousands. Money paid back has a minus sign
or stands in brackets: `-20.00`, `(20.00)`.

A row that can't be read is reported on standard error as `line 7: bad amount 'abc'` or
`line 7: bad date '...'`. The other rows are still imported and the exit code is 1.

At the end `import` prints `12 new gifts`.

## Who is who

A person is recognised by email address. Capitals and spaces around it make no difference.
Without an address the name decides, again without regard to capitals, extra spaces or the
way an accent is encoded. If exactly one person with an address has that name, it is that
person, no matter which of the two was added first. Otherwise all entries with that name
and without an address are one donor of their own.

A donor keeps the name under which they were first added.

## Which gift is which

Bank files overlap, and people import the same file twice, so the import has to tell a
gift it knows from a new one:

- The reference identifies a gift. Capitals and spaces in it make no difference. If a
  known reference comes with another date, amount or donor, the bank has corrected it and
  the file wins. No second gift is added.
- Gifts without a reference are the same if donor, date and amount are the same. Two such
  rows in one file are two gifts. After the import there are as many of them as the file
  with the most of them has, never the sum over all files.
- One bank leaves the reference out of its short export. So a row without a reference can
  also stand for a known gift that has one, if donor, date and amount are the same.
- Before 2025 the program did not save references, and gifts from cash lists never had one.
  If a row with a reference finds no gift with that reference, but there is a gift without
  one by the same donor, on the same date and with the same amount, then it is that gift,
  and it gets the reference. One old gift can only stand for one row.

## The data file

    {
      "donors": [{"id": 1, "name": "Zoë Müller", "email": "zoe@example.org"}],
      "gifts": [{"donor": 1, "date": "2025-01-05", "amount": "50.00", "reference": "B-100"}]
    }

`reference` is missing on old gifts. Files in use can hold the same person more than
once, with the address in different spellings. Such entries count as one donor
everywhere: the first one gives the name.
