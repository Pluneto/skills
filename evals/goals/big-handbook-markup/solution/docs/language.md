# The language

    = Rowing club handbook
    :season: 2026

    == Boats
    The *eight* is kept in _shed 2_. In {season} it has new `oars-7`.
    See link:https://example.org/boats[the list of boats].

    * Check the hull
    * Sign the book

    . First
    . Second

    // nobody sees this

    ----
    anything at all
    ----

## Blocks

- The first line that isn't empty or a comment can be the title: `= Title`.
- `==`, `===` and `====` start a section of level 2, 3 and 4.
- `:name: value` sets a value from this line on. Setting it again changes it from there on. Names are small letters, digits and `-`, and start with a letter.
- Lines that start with `* ` are a list, lines that start with `. ` a numbered list.
- Between two lines of `----` everything is shown as it is. Nothing in there means anything, whatever it looks like.
- A line that starts with `//` is a comment. Nothing in it means anything either.
- All other lines are paragraphs. An empty line or the start of another block ends a paragraph.

- `[[boat-rules]]` right above a heading gives it that id.
- Lines between two lines of `|===` are the rows of a table, `| Boat | Seats`. The first is the header, and all rows have as many cells. `\|` is a bar in a cell.
- `toc::[]` lists the sections of levels 2 and 3.

## Several files and conditions

- `include::boats/rules.folio[]` puts another file there, seen from the folder of this one. Its title becomes a section of level 2. `[+1]` moves its sections one level down; nested parts add up. Level 4 is the deepest.
- Lines between `when::board[]` and `end::[]` count only if `board` is set, those between `unless::board[]` and `end::[]` only if it isn't. The lines themselves leave no trace.
- What is opened in a file is closed in that file.

## In a line

- `*strong*`, `_emphasis_` and `` `code` ``. Signs inside `code` mean nothing.
- `{name}` is the value that was set last above this place. A value goes in as it is; signs in it mean nothing. A name that isn't set is a problem.
- `link:https://example.org[text]` is a link. The text can have `*strong*` and the like in it.
- `<<boat-rules>>` is a link to the section with this id, `<<boat-rules,these rules>>` one with its own words. Not in headings.
- `note:[text]` is a note at the end of the page. Brackets in it match or have a backslash. Not in another note.
- A backslash in front of a sign turns it into ordinary text, and the backslash goes: `\*`, `\{season}`, `\link:x[y]`. This holds for every sign of the language, also for those that start a line, as in `\== not a section`. A backslash in front of anything else is just a backslash.

## Older files

Files from before 2024 close their headings, `== Boats ==`, and set values with `:season = 2026`. Both still work. Some have a byte order mark, and some have Windows line ends.
