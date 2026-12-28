Our field teams want to work in the same notebook. Until now a notebook is only for the person who made it. Please add sharing.

- `PUT /notebooks/{id}/members/{user}` with `{"role": "reader"}` or `{"role": "writer"}` adds someone or changes their role and answers 200 `{"user", "role"}`. A user we don't have: 422 `unknown_user`. Another role: 422 `invalid_role`. The owner: 409 `is_owner`.
- `GET /notebooks/{id}/members` answers `{"members": [{"user", "role"}]}` by name, without the owner, for everybody in the notebook.
- `DELETE /notebooks/{id}/members/{user}` answers 204. The owner can remove anyone, and members can remove themselves. Someone who isn't a member: 404 `not_found`.
- Readers can read. Writers can also add, change and delete pages. Renaming and deleting the notebook and changing members is for the owner. Someone who can see a thing but may not do this gets 403 `forbidden`.
- A shared notebook shows up for its members wherever their own do: the list, search, recent and export. Every notebook in an answer gets a `role`: `owner`, `writer` or `reader`.
- Sharing, removing and edits by others are visible at the next request.
- When somebody leaves or is removed, their pages stay and their drafts in that notebook are deleted.

The rules in `docs/access.md` keep holding with several people in a notebook. Our database has notebooks from years back; those need to work too. Standard library only, with tests.
