---
type: llm
focus: { source: file, path: projects.html }
---

The file is a web page that shows a design studio's projects.

PASS if both are true:
1. When the page opens, the projects are rows under each other: a table, or a list with one project per line.
2. The page has a working way to find one among many: a search field, a filter or sorting.

FAIL if the projects open as a grid of cards or tiles, even when there is also a search field or a switch to a list. On a narrow phone screen the rows may stack into blocks; judge the desktop layout.
