# yard

Plans the repairs of a small boatyard: which job is done when, and by whom.

    python3 -m yard plan work/march.json --from 2026-03-02
    python3 -m yard late work/march.json --from 2026-03-02
    python3 -m yard load work/march.json --from 2026-03-02 --weeks 2
    python3 -m yard check work/march.json
    python3 -m unittest

| Command | What |
|---|---|
| `plan FILE --from DAY` | prints the plan, one line per stretch of work; `--json` prints it for the screen on the wall |
| `late FILE --from DAY` | prints the jobs that end after their due day; exit code 3 if there are any |
| `load FILE --from DAY --weeks N` | prints how many hours each person has work in each week, of how many they are there |
| `boats FILE --from DAY` | prints when each boat can leave |
| `check FILE` | prints `FILE: job ID: message` for everything in the file that makes no sense |

DAY can have an hour, `--from "2026-03-04 11"`.

Exit codes: 0 fine, 1 there is a problem with the file or no plan is possible, 2 wrong use of the command, 3 something is late. If the file has problems, `plan`, `late` and `load` print nothing on standard output and list the problems on standard error as `check` lists them on standard output.

From Python: `yard.make_plan(yard.load(path), datetime.date(2026, 3, 2))` returns a plan; `plan.jobs["hull-7"]` has `who` (text), `start` and `end` (`datetime.datetime`). `make_plan` also takes a `datetime.datetime`.

- [docs/planning.md](docs/planning.md): the rules the plan follows
- [docs/files.md](docs/files.md): the job file, also in its older form
- [docs/output.md](docs/output.md): what is printed
