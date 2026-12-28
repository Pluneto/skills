# Design contract (maintainers)

What the `design` plugin (design-review, ui-craft) promises the skills and files outside it. The rules themselves live in the skills; this page says who depends on them, so a change doesn't break a reader. Reasons are in [design-audit.md](design-audit.md).

| Promise | Lives in | Read by |
|---|---|---|
| Neither skill questions the user. Choices go under **Open questions**: numbered, recommended option first and marked, a one-line pro and con each | design-review `SKILL.md` (full format), ui-craft `SKILL.md` (Report) | plan-this and build-this, which settle them; interview, which takes them as they are |
| With neither a caller nor a user to answer: the recommended option, noted as `Assumed: <choice> (<why>)` | both | whoever reads an unattended run |
| Output order: Verdict, Assumptions, Alternatives, Findings (Blocker, Major, Minor), Decisions for the plan, Checks for Done when, Open questions | design-review `SKILL.md` | plan-this: decisions, Done-when lines, interview questions |
| Planning writes nothing. design-review writes `plans/<topic>-design.md` only when no plan can hold the review, and `PRODUCT.md` only on Apply | design-review | plan-this |
| `PRODUCT.md` format, and permanent IDs (`UT-NN`, `UT-NN-M1`, `BL-M1`) that are never renumbered or reused | design-review `references/product-md.md` | `PRODUCT.md` files, plans, code and migrations in users' repos |

Older files may name `product-context`, or cite a glossary entry (`G-COM-03`) under **Based on**. Both stay valid.

## No-asking gate

`scripts/validate` fails when any file under `plugins/design/` contains `AskUserQuestion`, "question tool", "ask the user", "ask which" or "ask only" (case-insensitive). A design skill that asks for itself can't run inside another skill. Write the positive instead: "add it to Open questions", "state the assumption".
