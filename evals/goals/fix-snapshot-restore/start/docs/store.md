# The store

    objects/ab/cdef...    content, compressed with zlib, named after the SHA-256 of the content
    snapshots/ID.json     what was in the folder, and which content belongs to which file
    index.json            the size of every object, so that not every file has to be opened
    seen.json             the content of files seen before, to skip reading unchanged ones

`objects` and `snapshots` are the truth. The two JSON files in the store itself only save
time. If one is missing, unreadable or wrong, the result of a command must be the same.

## Commands

- `create` notices every edited file, also when a program changed it without changing its
  size and put the old modification time back. An unreadable or empty folder is fine,
  empty folders and symbolic links are kept, and so is the executable bit.
- `restore` writes into a folder that does not exist yet or is empty. If content is missing
  or damaged it restores everything else, prints `PATH: content is missing` for each such
  file on standard error and ends with exit code 3. It never writes damaged content.
- `prune --last N` removes all but the newest N snapshots. Pinned snapshots always stay
  and do not count towards N. Content that no snapshot needs any more is removed.
- `forget` removes one snapshot and the content only that snapshot needed. A pinned
  snapshot is not removed, exit code 2.
- `verify` checks all content by reading it. It prints `ID PATH` for each file that can't be
  restored and ends with exit code 3 if there are any.
- `stats` counts the objects that are in the store and their size before compression.

## Damage

The machine can stop at any moment, also in the middle of writing a file. What is left
must not harm later commands. When `create` comes across content whose object is missing
or damaged, and the folder still has the file, it stores the content again. That also
heals older snapshots with the same content.

## At the same time

Commands may run at the same time in several processes. One that changes the store waits
until the other is ready.
