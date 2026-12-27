# Domain language and decisions

`GLOSSARY.md` holds the project's terms and `docs/adr/` its hard-to-reverse decisions. Other skills find and parse both, so the layouts are fixed.

The aim is one meaning per term, with the glossary, the code and the user's words in agreement. Look up how a term is used. When only the user can say what is meant, put the conflict to them as one concrete question ("the code cancels whole Orders, you describe partial cancellation: which holds?"); with no user, take the reading the code supports and list it under Assumptions. Write each change as soon as it is settled, and name any disagreement that remains.

## GLOSSARY.md

- **Single context** (most repos): one `GLOSSARY.md` at the repo root.
- **Several contexts**: `GLOSSARY-MAP.md` at the root links each context's own `GLOSSARY.md` (`- [Ordering](./src/ordering/GLOSSARY.md): receives and tracks customer orders`) and, under `## Relationships`, says how contexts relate (`- **Ordering → Fulfillment**: Ordering emits OrderPlaced; Fulfillment starts picking`).

```md
# {Context name}

{One or two sentences: what this context is and why it exists.}

## Language

**Order**:
A customer's request to buy one or more products.
_Avoid_: Purchase, transaction
```

An entry is one term, one or two sentences on what it *is*, and the rejected synonyms under `_Avoid_`. Domain concepts only: no general programming terms or implementation details. Subheadings may group terms. Create the file when there is a first term to put in it.

## ADRs

Write one only when all three hold: the decision is **hard to reverse**, **surprising without context** (a later reader would wonder, or "fix" it), and **a real trade-off** between alternatives.

It goes in `docs/adr/NNNN-slug.md`, the next number after the highest present (a context's own decisions in `<context>/docs/adr/`): a title and one to three sentences of context, decision and reason. Add a `Status` frontmatter (`proposed | accepted | deprecated | superseded by ADR-NNNN`), options considered or consequences only when a reader needs them.
