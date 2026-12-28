---
name: design-review
description: "Challenge a design and propose a better one: backend, API, user flow, bot, or PRODUCT.md user-types. Use for \"is this the right approach\" or \"will this hold up\"."
---

# Design review

Judge the approach before its details: starting from zero, would you choose this? Compare it with designs that differ in kind, including the simplest that meets the need. Recommend a better end state outright, however late; if it is more complex to build and run, show what it gains and costs. Over-building is as much a fault as under-protecting.

- For a running system, give the ideal, the route to it and a cheaper fallback.
- During a build, reopen an agreed decision only for a Blocker.
- Where load matters, show the arithmetic now, in one year and in three, and what saturates first.
- Whatever you advise leaving out gets the measurable signal that would bring it back.
- For a chat bot or notifications, read [references/chat.md](references/chat.md).

While planning, write no files. Otherwise save to `plans/<topic>-design.md` only when no plan can hold the review.

## Output

In this order, skipping what doesn't apply:

1. **Verdict**
2. **Assumptions**: mark those that would flip the verdict.
3. **Alternatives**: the pick, and what would make you switch.
4. **Findings**: each with evidence and a fix.
   - **Blocker**: correctness, security, data loss, a flow some users can't complete.
   - **Major**: a casual hard-to-undo choice, failure at the target load, an accessibility failure, a missing empty, loading or error state.
   - **Minor**: the rest.
5. **Decisions for the plan**: rows of `Decision | Choice | Why`.
6. **Checks for Done when**: checkable statements ("two concurrent purchases of the last place: exactly one succeeds").
7. **Open questions**: the user's choices, at most four, or `None.`

```markdown
### Open questions

1. <The question, with the one fact that makes it matter>?
   - **<Option> (Recommended)**: pro <one line>; con <one line>.
   - **<Option>**: pro <one line>; con <one line>.
```

Never put these to the user yourself: a calling skill gets them back open and settles them by its own rules. With neither a caller nor a user to answer, take the recommended option and note `Assumed: <choice> (<why>)`. Called by the user, pass them to **interview**, then finish with the answers; without interview, end on them.

## Who it is for

`PRODUCT.md` at the repo root (or a legacy `UX/User_Types.md`) ranks user-types and gives their needs permanent IDs (`UT-03`, `UT-03-M2`, `BL-M1`) that code and plans cite. Never renumber or reuse one.

- **It exists**: check each feature against the needs of the types it touches. An uncovered Must is a Blocker for a type the goal targets and Major for others; a broken Won't is Major. When needs conflict, rank 1 beats 2; name the loser. Checks cite the ID.
- **To draft, edit, rank, convert or apply it**, read [references/product-md.md](references/product-md.md). Draft one when the repo has none and the design depends on who may do what.
