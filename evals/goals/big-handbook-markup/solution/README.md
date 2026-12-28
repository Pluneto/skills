# folio

Turns the handbook of a rowing club, written as plain text, into a web page or into text for a mail.

    python3 -m folio html handbook/handbook.folio > handbook.html
    python3 -m folio text handbook/handbook.folio
    python3 -m folio check handbook/handbook.folio
    python3 -m unittest

| Command | What |
|---|---|
| `html FILE` | prints the page |
| `text FILE` | prints plain text, 72 characters wide |
| `check FILE` | prints one line per problem, `FILE:LINE: message` |
| `outline FILE` | prints the sections with their ids, one per line, two spaces deeper for each level |
| `links FILE` | prints `FILE:LINE: address` for every link, so that the secretary can check them |

Every command takes `--set board` or `--set season=2027`, as often as needed. This wins over the `:season:` lines in all files.

Exit codes: 0 fine, 1 there are problems, 2 wrong use of the command. If a file has problems, all commands but `check` print nothing on standard output and list all problems on standard error, just as `check` lists them on standard output.

- [docs/language.md](docs/language.md): how handbooks are written, also in older files
- [docs/output.md](docs/output.md): what comes out
