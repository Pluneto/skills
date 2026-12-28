# lockers

Runs a wall of parcel lockers: couriers drop parcels, customers open a door with a code.

    python3 -m lockers serve DATA.json --port 8080
    python3 -m lockers nightly DATA.json
    python3 -m lockers report DATA.json 2026-11

- `serve` is the service behind the doors, the courier app and the office page.
- `nightly` reminds customers and takes back parcels that were not collected. It is started
  by a timer at ten in the evening, and by hand when the timer failed. It prints
  `2 reminders, 1 expired`.
- `report` prints a CSV of the parcels that were collected in a month.

Messages are not sent by the program itself. It adds a line to `outbox.jsonl` in the folder
of the data file, and a gateway picks them up. The nightly job waits for the gateway after
each message, which can take a while.

Documentation:

- `docs/rules.md`: what customers were promised
- `docs/api.md`: requests and answers of the service
- `docs/data.md`: the data file, also as older versions wrote it

## Training wall

Three environment variables are used on the training wall and in tests:

- `LOCKERS_CLOCK`: a file with a time such as `2026-11-03T14:05:00Z`. It is read whenever the
  program needs the time.
- `LOCKERS_NUMBERS`: a file with one number per line. New codes are made from these numbers
  instead of random ones, from top to bottom. A number that was taken is removed from the file.
- `LOCKERS_GATEWAY_DELAY`: how many seconds the gateway needs for a message of the nightly job.

Tests: `python3 -m unittest`
