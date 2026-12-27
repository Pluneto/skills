# shoptime

Keeps the hours of a small workshop: who worked how long on which job. Python 3 standard library only.

    python3 -m shoptime person add Ada --rate 45 [--badge 0042]
    python3 -m shoptime person rate Ada 48.50 --from 2026-04-01
    python3 -m shoptime person badge Ada 0043
    python3 -m shoptime person rename Ada "Ada Example"
    python3 -m shoptime person list
    python3 -m shoptime job add B12 "Oven door" --customer "Café Blau" [--budget 10:30] [--rate 60]
    python3 -m shoptime job add INT1 "Tidying up" --internal
    python3 -m shoptime job change B12 [--title T] [--customer C] [--budget H:MM] [--rate R]
    python3 -m shoptime job close B12 [--on 2026-03-31]
    python3 -m shoptime job list
    python3 -m shoptime log Ada B12 2026-03-02 1:30 [--note "hinges"]
    python3 -m shoptime fix 17 [--who W] [--job J] [--day D] [--time H:MM] [--note N]
    python3 -m shoptime drop 17
    python3 -m shoptime hours [--month 2026-03] [--job B12] [--who Ada]
    python3 -m shoptime import clock.csv [--dry-run]
    python3 -m shoptime report 2026-03 [--csv FILE]
    python3 -m shoptime lock 2026-03
    python3 -m shoptime unlock 2026-03
    python3 -m shoptime months

The data is in the folder `shop`, or the one named by `SHOPTIME`.

- [docs/data.md](docs/data.md): the files and their older forms
- [docs/rules.md](docs/rules.md): how hours and money are counted
- [docs/output.md](docs/output.md): how we print and write things

Tests: `python3 -m unittest`
