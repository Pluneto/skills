# keep

Keeps snapshots of a folder in a store. Each content is stored once.

    python3 -m keep STORE create FOLDER
    python3 -m keep STORE list
    python3 -m keep STORE restore ID TARGET
    python3 -m keep STORE pin ID
    python3 -m keep STORE forget ID
    python3 -m keep STORE prune --last N
    python3 -m keep STORE verify
    python3 -m keep STORE stats

`create` prints `created ID`, the store is made when it does not exist. `list` prints one
line per snapshot, oldest first: `ID  12 files` and ` pinned` at the end where it applies.
`stats` prints `objects 12  bytes 3456`.

Exit codes: 0 fine, 2 wrong use or unknown snapshot, 3 content is missing or damaged.

`docs/store.md` describes the store and what each command promises.

Tests: `python3 -m unittest`
