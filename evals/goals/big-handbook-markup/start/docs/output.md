# What comes out

## Both

- What a person typed is never lost without a problem being reported.
- All problems are found in one go and listed in the order in which a reader comes across them.
- The output depends on nothing but the files and the command line: the same input gives the same output.

## The page

- Everything typed is escaped. The page has no scripts.
- Every section heading has an `id`. It is made of its text without formatting: small letters and digits stay, everything between them becomes one `-`. When an id is taken already, the next one gets `-2`, then `-3`. No two things on a page have the same `id`.
- A paragraph is one `<p>`, with its lines joined by a space.

## The text

- Paragraphs and list items are wrapped at 72 characters. Lines after the first of a list item are indented as far as its text. Words are never cut.
- Sections of level 2 are underlined with `=`, all deeper ones with `-`, as long as the heading.
- Formatting signs are left out. A link is `text (address)`.
- Blocks have one empty line between them. The text ends with one line end.
