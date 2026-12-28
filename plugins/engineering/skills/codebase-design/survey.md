# Survey

Find **deepening opportunities**: refactors that turn shallow modules into deep ones. A survey changes nothing in the repo and runs to the end without questions.

Scope is what the user named, otherwise the areas that keep changing in the commit history, since deepening pays off through future changes. Use the project's own names from `GLOSSARY.md`. Raise a candidate that contradicts an ADR in `docs/adr/` only when the friction justifies reopening it, and mark it so.

Report, in the form that shows the structure best (a before and after diagram where prose would not):

- **Candidates, ranked, each verified in the code by you**: files read, callers checked, deletion test applied. A sub-agent's finding is a lead until you confirm it. Each has the files, the friction, the change, the gain in leverage, locality and tests, and a strength: `Strong`, `Worth exploring` or `Speculative`.
- **The top candidate, designed**: its interface, seam and adapters, and which tests replace which.
- **Open questions** that are the user's, such as reopening an ADR, a change users would notice, or how much to take on: numbered, recommended option first and marked, a one-line pro and con each. The design assumes the recommended options.
- **A goal for `/plan-this`**: what to build, the constraints, and the decisions already taken.

When the user rejects a candidate for a reason a later survey would need, record it as an ADR ([domain.md](domain.md)).
