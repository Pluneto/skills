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

## In a line

- `*strong*`, `_emphasis_` and `` `code` ``. Signs inside `code` mean nothing.
- `{name}` is the value that was set last above this place. A value goes in as it is; signs in it mean nothing. A name that isn't set is a problem.
- `link:https://example.org[text]` is a link. The text can have `*strong*` and the like in it.
- A backslash in front of a sign turns it into ordinary text, and the backslash goes: `\*`, `\{season}`, `\link:x[y]`. This holds for every sign of the language, also for those that start a line, as in `\== not a section`. A backslash in front of anything else is just a backslash.

## Older files

Files from before 2024 close their headings, `== Boats ==`, and set values with `:season = 2026`. Both still work. Some have a byte order mark, and some have Windows line ends.
