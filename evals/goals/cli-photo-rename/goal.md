My photos are called `IMG_4711.jpg`. Please add a command that gives them real names:

    python3 -m photobox rename "{date} {title}" [PHOTO ...] [--dry-run]

- The template can use `{date}` (`2024-05-01`), `{time}` (`142233`), `{camera}` and `{title}`. Anything else in braces is a wrong command line. Without PHOTO it renames everything. Folder and ending stay the same.
- If a photo lacks a value the template uses, or its file is missing, rename nothing at all, name that photo and exit 1.
- When several photos in a folder would get the same name, the earliest taken one gets it and the next ones get `-2`, `-3` and so on. For the same moment, the old name decides. A name that belongs to any other file is skipped the same way: never overwrite anything. Running the same command again must rename nothing.
- docs/library.md has our rules for names and for files that belong to a photo.
- Albums and everything else in the library still work afterwards.
- It prints `<old path> -> <new path>` for each photo whose name changes, sorted by old path. `--dry-run` prints the same and changes nothing.
- If something goes wrong half way, put everything back and exit 1.
- `rename --undo` takes back the last rename, once. Titles and albums I changed in the meantime must survive. If a file is in the way, it changes nothing and exits 1.

Add tests and update the docs.
