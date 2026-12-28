I use this little backup tool for our design folder and last night's backup is broken. `restore` said

    logo.svg: content is missing

and `logo.svg` was not in the restored folder. `create` had printed `created` as always. The same file restores fine from a snapshot of last month. What makes it stranger: we had thrown `logo.svg` away in spring and put it back last week, unchanged.

A colleague saw something similar: they changed a colour in a style sheet and the restored file still had the old colour.

I think the disk is dying or `restore` has a bug. The disk check came back clean, so please look at the program.

What I expect afterwards:

- A snapshot that `create` reports as created can be restored completely, byte for byte. That also goes for the backup stores we have now, whatever state they are in after months of use, a full disk once and a few power cuts. I can't throw them away, the old snapshots are needed.
- `docs/store.md` says how the store works and what the commands promise. Where the program does something else, the program is wrong.
- `create` runs from a timer every hour, `prune` once a week and sometimes by hand, so they do overlap.
- An unchanged file must not be stored twice. The store is big enough as it is.

The commands and their output stay the same. Add tests for what you find.
