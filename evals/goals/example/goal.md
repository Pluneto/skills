Add two features to this bookmarks CLI:

- `search <words...>`: prints the bookmarks whose title, URL or note contains every given word, ignoring case, one per line in the same format as `list`. Bookmarks that match in the title come before those that match only in the URL or note.
- `export <file>`: writes all bookmarks to a file that a web browser can import as bookmarks (the Netscape bookmark HTML format).

People already have bookmark files made by earlier versions, and some of those have no notes. Standard library only. Cover both features with tests.
