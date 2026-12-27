Our handbook has outgrown one file and needs things folio can't do yet.

**Parts.** `include::boats/rules.folio[]` on its own line puts another file there, seen from the folder of the file the line is in. It stands between blocks, and the values it sets go on counting afterwards. Its title becomes a section of level 2. `include::rules.folio[+1]` moves all its sections one level down, the title too, `+2` two, and nested parts add up. A section below level 4 is a problem at its line. A missing file, or one that includes itself, also through others, is a problem at the `include` line. A `----` or `when` has to be closed in its own file.

**Conditions.** Lines between `when::board[]` and `end::[]` only count if `board` is set, even to nothing; `unless::board[]` is the opposite. They can be nested. These lines themselves leave no trace: a list or paragraph goes on across them. What is left out sets no values, includes nothing and has no problems. An `end` too many is a problem at its line, a missing one at the `when` or `unless`.

**Command line.** Every command takes `--set board` and `--set season=2027`, as often as needed. This wins over the `:season:` lines in all files.

**References.** `[[boat-rules]]` on the line right above a heading gives it that id; anywhere else, or for the second time, it is a problem. `<<boat-rules>>` is a link with the heading's text and `<<boat-rules,these rules>>` one with its own text. Ids folio makes work too, but give way to ids given anywhere on the page. An unknown id is a problem, so is a reference inside a heading. In plain text only the words appear.

**Notes.** `note:[Ask the *coach*.]` puts a number there and the note at the end, numbered in the order of reading. Brackets inside match or are written `\[` and `\]`. A note inside a note is a problem. A note in a heading isn't part of the id, the contents, the outline or a reference. In HTML the number is `<sup><a id="ref-1" href="#note-1">1</a></sup>`, and at the end comes `<ol class="notes"><li id="note-1">Ask the <strong>coach</strong>. <a href="#ref-1">back</a></li></ol>`. In plain text it is `[1]`, and at the end comes a section `Notes`, underlined like level 2, with `[1] Ask the coach.` for each, wrapped like list items, with no empty lines between them.

**Tables.** Between two lines `|===`, each line is a row such as `| Boat | Seats`, and the first is the header. `\|` is a bar in a cell, and cells can hold everything a paragraph can. A row with more or fewer cells than the header is a problem at its line, and so is a table that isn't closed. HTML: `<table><tr><th>Boat</th>...</tr><tr><td>...</td></tr></table>`. Plain text: columns as wide as their longest cell, two spaces between them, dashes below the header over the full width of each column, no spaces at line ends, never wrapped. A column with only whole numbers below the header is aligned right.

**Contents.** `toc::[]` on its own line lists all sections of levels 2 and 3, wherever they are: in HTML `<ul class="toc"><li class="level-2"><a href="#boats">Boats</a></li>...</ul>`, in plain text one per line, level 3 two spaces in.

`outline`, `links` and `check` know all of this, with the file and line where things really are. Our handbooks must come out as they do now, and what `docs/` promises holds for the new things too. Please add tests and docs.
