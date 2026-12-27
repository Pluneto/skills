We want to change settings without an editor, and to share settings between houses.

- `set FILE KEY VALUE` changes a setting. Afterwards `get` prints exactly that value. If FILE has the setting, only its value changes. A new one goes to the end of its section, and a new section to the end of the file. Nothing else in the file changes, not even the spacing or the comment behind the value.
- `set` refuses a value that `check` would complain about, with exit code 1.
- `unset FILE KEY` removes a setting, so that `get` says it isn't set. Comment lines stay.
- A line `include shared/north.conf` reads another file at that point, seen from the folder of the file the line is in. The other file starts outside any section, and after it the section from before goes on. As always, the last one counts, whichever file it is in. Included files can include others. A missing file or a circle is a problem, reported with the file and line of the `include`.
- `set` and `unset` never touch an included file. If a setting also comes from an included file, `unset` can't remove it: refuse, name that file, and leave FILE as it is.
- `list FILE --origin` prints `shared/north.conf:3: north.temp_min = 12`, where the value that counts comes from. `check` names the right file too.

Existing files must keep working as they are. Add tests and update the README and `docs/format.md`.
