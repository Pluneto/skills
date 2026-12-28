# The data file

    {
      "zone": "America/Halifax",
      "lockers": [{"number": 7, "size": "M", "broken": false}],
      "parcels": [
        {
          "id": 12, "name": "Ann", "phone": "+15550100", "size": "S", "locker": 7,
          "code": "482913", "state": "waiting", "arrived": "2026-11-03T18:05:00Z",
          "closed": null, "paid": null, "reminders": ["first"],
          "extended": 3, "old_codes": ["111222"]
        }
      ]
    }

All times are in UTC. `closed` is the time at which the parcel was collected or returned.
`paid` is the amount that was paid at the door, as text. `extended` is the number of days by
which the last day was moved, `old_codes` are codes that were replaced. Both can be missing.

Files are not converted when the program is updated, so older parcels stay as they were:

- The version of 2024 wrote `code` as a number, so without zeros in front.
- It had no `state`. Such a parcel is collected when `closed` has a time, and waiting otherwise.
- It wrote `"reminded": true` instead of `reminders` when the first reminder had been sent.
- It did not write `paid`. For the report the fee is then worked out from the days.

The nightly job and the service use the file at the same time. Whoever changes it holds the lock
on the `.lock` file next to it and reads the file again first.

## outbox.jsonl

One line for each message, new lines at the end:

    {"to": "+15550100", "kind": "arrived", "parcel": 12, "text": "Your parcel is in locker 7. Code: 482913"}

`kind` is `arrived`, `code`, `first` or `final`. The gateway remembers how far it has read, so lines
are never changed or removed.

## The report

    id,collected,days,fee,extended
    12,2026-11-08,5,1.00,no
    total,,,1.00,

One line for each parcel that was collected in the month, by the day at the wall, in the
order in which they were collected. `fee` is what was really paid.
