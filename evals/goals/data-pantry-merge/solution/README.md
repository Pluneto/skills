# pantry

What is in the pantry, in one JSON file. Python 3 standard library only.

    python3 -m pantry buy eggs 10 [--unit pcs]
    python3 -m pantry use eggs 2
    python3 -m pantry count eggs 7
    python3 -m pantry place eggs fridge
    python3 -m pantry min eggs 6
    python3 -m pantry rename eggs "brown eggs"
    python3 -m pantry rm "brown eggs"
    python3 -m pantry list
    python3 -m pantry shopping
    python3 -m pantry merge /media/stick/pantry.json

- `buy` adds to the quantity. An item we don't have yet is made.
- `use` takes away, at most what is there.
- `count` is for stocktaking and says how many there are. It also makes an item we don't have yet.
- `place`, `min`, `rename`, `use` and `rm` are refused for an item we don't have, and `rename` for a new name that
  is in use.
- `rm` forgets everything about the item.
- `shopping` lists what is missing to the `min` quantity.
- `merge` brings in everything that was entered in another pantry file, as if it had been typed here at the time.

The pantry is `pantry.json`, or the file named by `PANTRY`. See [docs/file.md](docs/file.md).

Exit codes: 0 done, 1 refused (`pantry: <message>` on stderr), 2 wrong command line.

Tests: `python3 -m unittest`
