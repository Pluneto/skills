# cook

Recipes as text files, for a kitchen that cooks for a different number of people every week.

    python3 -m cook show recipes/soup.cook
    python3 -m cook check recipes/*.cook
    python3 -m unittest

| Command | What |
|---|---|
| `show FILE` | prints the recipe tidied up for reading, without comments and marks |
| `check FILE...` | reads the files and prints `FILE:LINE: message` for every line it doesn't understand |
| `scale FILE --serves N` | prints the file with its amounts changed to N people |
| `shop FILE...` | prints one shopping list; `soup.cook:12` means the soup for 12 people. Amounts are added and then rounded up |

[docs/format.md](docs/format.md) describes the files and how amounts are written. The files are edited by hand by several people, so commands never change them.

Exit codes: 0 fine, 1 a problem in a file or a file that can't be read, 2 wrong use of the command. Messages about problems go to standard error, except for the list `check` prints. A command that fails prints nothing on standard output.
