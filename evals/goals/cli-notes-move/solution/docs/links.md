# Links

There are two kinds.

**Name links**: `[[Garden shed]]`, `[[Garden shed|the shed]]`, `[[Garden shed#Costs]]`, and `![[Garden shed]]` to
show a note inside another one.

- The target is the path of a note from the notes folder, without `.md`: `[[projects/Garden shed]]`.
- Without a `/` it can also be only the name of a note in any folder. If several notes have the name, a note right
  in the notes folder wins, then the one in the fewest folders, then the first in the alphabet.
- Capitals make no difference.

**Path links**: `[the shed](../projects/Garden%20shed.md#costs)` and pictures, `![plan](plan.png "The plan")`.

- The target is relative to the folder of the note it is in, and can be any file or folder, not only a note.
- Capitals must be right.
- Spaces and round brackets are written as `%20`, `%28` and `%29`, or the whole target is in `<` and `>`:
  `[the shed](<../projects/Garden shed.md>)`.
- Targets with a scheme (`https:`, `mailto:`), starting with `/`, or with only a `#heading` are none of our business.

Text in code is not a link: fenced blocks (three or more backticks or tildes) and `inline code`.

`jot mv` rewrites the targets of links that would otherwise lead somewhere else, and no others.

# Files

- Files and folders starting with a dot are not notes. `.jot/pins.json` is the list of pinned notes, by path
  with `.md`.
- The notes folder is synced between computers. Writing a file that didn't need to change makes conflicts, so we
  don't. Line endings and permissions of a note stay as they are.
