# photobox

A catalogue for a folder of photos. Python 3 standard library only.

    python3 -m photobox scan
    python3 -m photobox list [--album NAME]
    python3 -m photobox set 2024/IMG_1.jpg [--title T] [--camera C] [--taken 2024-05-01T14:22:33]
    python3 -m photobox album Summer 2024/IMG_1.jpg 2024/IMG_2.jpg
    python3 -m photobox cover Summer 2024/IMG_1.jpg
    python3 -m photobox check
    python3 -m photobox remove 2024/IMG_1.jpg

The library is the current folder, or the folder named by `PHOTOBOX`. Photos are called by their path in it.
[docs/library.md](docs/library.md) describes the library.

Exit codes: 0 done, 1 refused or, for `check`, something is wrong with the library, 2 wrong command line.
Messages go to stderr as `photobox: <message>`.

Tests: `python3 -m unittest`
