# seed library

The public list of a neighbourhood seed library: people look up what we have and pick it up on Saturday.

    python3 -m seeds data/seeds.csv --port 8000
    python3 -m unittest

`seeds.site.respond(target, path)` answers one request. `target` is the path and query of the address, `path` is the CSV file. It returns `(status, content type, text)`.

## Addresses

| Address | What |
|---|---|
| `/` | the list, 20 seeds per page; see the parameters below |
| `/seed/<number>` | one seed; `from` holds the query of the list the visitor came from, for the way back |
| `/seeds.csv` | the same list as a download; takes the same parameters as `/` and holds all pages |

| Parameter | What |
|---|---|
| `q` | every word is in the name or the notes |
| `type` | one of these types; can be repeated |
| `month` | 1 to 12: can be sown in this month. Seeds without `sow` are left out |
| `stock` | `1`: only seeds that are still there, counted or not |
| `sort` | `name`, `new` or `packets`; seeds without a day or number go last |
| `page` | from 1; past the end shows the last page |

`/?type=bean` and the like are printed on thousands of seed packets as QR codes. Packets from before 2024 carry the old names in `catalog.OLD_TYPES`, such as `/?type=beans`. All of them have to keep working.

A parameter or value the site does not understand is ignored, never an error. People share links with all kinds of junk in them.

## How pages behave

- Everything works without JavaScript and with the keyboard alone. Every field has a visible label.
- The text of a link makes sense when read out on its own. Two links on one page with the same text go to the same place.
- Text from the file or the visitor can contain anything and is always escaped.
- Names are sorted and searched ignoring case and accents, so `Énorme` is found by `enorme` and comes before `Fern`.

## The file

The volunteers keep `seeds.csv` in a spreadsheet and send it as it is.

| Column | What |
|---|---|
| `id` | number on the box |
| `name`, `notes` | text |
| `type` | one of the types in `catalog.TYPES` |
| `sow` | when to sow: a month (`Apr`), months in a row (`Mar-May`, or `Oct-Feb` over New Year), or several of these (`Mar-Apr, Sep`). Empty means nobody has written it down. |
| `packets` | how many are left. Empty means nobody has counted, but there are some. |
| `added` | the day it came in, `2025-04-12`. Empty for seeds from the first year, before we kept track. |

Spreadsheets run cells that start with `=`, `+`, `-` or `@`, so the download puts an apostrophe in front of them.
