When I rename a note in my file manager, links to it break. Please add `mv OLD NEW` to jot.

- OLD is a note, with or without `.md`, or a folder with everything in it. NEW is the new path in the notes folder, also with or without `.md`. If NEW ends with `/`, OLD keeps its name and goes into that folder. Missing folders are made.
- Afterwards every link in every note leads to the same note or file as before the move. That includes the links inside the moved notes, and links that would now lead somewhere else only because names have changed.
- Change nothing else. A link that still leads to the right place stays exactly as written. In the others only the target changes: the text, the `#heading` and the kind of link stay, and a link that was just a name stays just a name if that is enough to find the note. Links that were broken before are left alone.
- Pins move along.
- Refuse with exit 1, and change nothing, if OLD doesn't exist, if something is already at NEW, if NEW is outside the notes folder, or if a folder would go into itself. Changing only the capitals of a name must work.
- `mv --dry-run` lists the notes whose text would change, by their current path, one per line and sorted, and changes nothing.

docs/links.md describes how links work. Add tests and update the docs.
