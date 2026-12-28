# PRODUCT.md

A user-type is a role plus a goal: what someone may do and why they come. Situations such as phone use or a screen reader are contexts on a type, never extra types. Two candidates with the same access and goals are one type.

## Draft and Apply

**Draft** is the default and the only mode while planning. It writes nothing: return the proposed file, or the changed sections as before and after, under a **Draft** heading right after Findings.

- Take types from the goal and from evidence in the repo (role and permission definitions, admin and account routes, existing docs), named as the repo names them. A type resting on a guess is an Open question, and so is a role in the code that no type covers.
- The rank order is an Open question unless the user gave it. 1 is the type whose needs win when two conflict.
- Before changing or dropping an ID, search the repo for it and list every hit in Findings.
- Decisions for the plan gets one row: `Apply PRODUCT.md | <n> types as drafted, ranks per Open question 1 | <why>`.

**Apply** writes the approved draft with the answers folded in, when a caller says so (a milestone such as "Apply PRODUCT.md from Decisions #3") or once the user has answered. Then prove no ID was lost: run this on the old version (`git show HEAD:<path>`) and the new one, and compare. Only drops the user approved may differ, and no ID may define two entries.

```bash
grep -oE '\b(UT-[0-9]+(-[MSCW][0-9]+)?|BL-[MSCW][0-9]+)\b' <file> | sort -u
```

## Format

Headings, IDs and field labels are fixed; the wording inside them is free.

```markdown
# Product

<!-- Maintained with the design:design-review skill. IDs are permanent: never renumber or reuse them. -->

**What it is:** One or two sentences: what the product does and for whom.
**Next user-type ID:** UT-04

## User-types by rank

| Rank | ID | Name | Access | Must |
|---|---|---|---|---|
| 1 | UT-03 | Organiser | Elevated | 2 |
| 2 | UT-01 | Visitor | Anonymous | 3 |

## Baseline requirements

Every human user-type inherits these. Profiles never repeat them.

| ID | Priority | Requirement |
|---|---|---|
| BL-M1 | Must | Usable with keyboard and screen reader; meets WCAG 2.2 AA. |
| BL-M2 | Must | Works on a phone-sized screen as well as on desktop. |
| BL-M3 | Must | Errors say what went wrong and how to fix it, without losing what the user entered. |

## UT-03 · Organiser

**Rank:** 1
**Description:** A committee member who plans events and needs to know who is coming.
**Goals:**
- Publish an event with all practical details
- Know numbers in time to book the room and food
**Access level:** Elevated
**Contexts:** Desktop; Returning
**Based on:** None (written fresh)
**Evidence:** supabase/migrations/001_roles.sql:3; README.md:4

### Requirements

| ID | Priority | Requirement |
|---|---|---|
| UT-03-M1 | Must | Can publish an event without help from a developer. |
| UT-03-M2 | Must | Can see an up-to-date attendee count at any time. |
| UT-03-S1 | Should | Can message everyone who signed up. |
| UT-03-W1 | Won't | Handle payments for tickets. |
```

- **User-type ID:** `UT-NN`, taken from **Next user-type ID**, which then goes up by one. It stays above every ID ever used, dropped ones included (`git log -p -- PRODUCT.md`).
- **Requirement ID:** `UT-NN-<M/S/C/W><n>`, or `BL-<M/S/C/W><n>` in the Baseline. The letter matches the priority: `Must`, `Should`, `Could`, `Won't`. New ones take the next number never used for that type and letter.
- **Rank:** 1 to n, unique, the same in the table and the section. Re-ranking never touches an ID.
- **Order:** sections by ID, the table by rank. Every type is in both. The table's **Must** column counts the type's Must rows.
- **Access level:** one of `Anonymous`, `Signed-in`, `Elevated`, `Admin`, `System`.
- **Contexts:** any of Mobile; Desktop; Assistive tech; Slow/offline network; Language; Low digital confidence; First time; Returning. A non-human type has `none`.
- **Based on:** `None (written fresh)`. Older files may cite an entry such as `G-COM-03 Organiser`; keep it as it is.
- **Evidence:** `path:line` references or `User-specified`. Older files may say `Glossary only`.
- **Requirements:** each is a need a feature could satisfy ("Can see which events still have places"), not a feature ("Event list with capacity badge"). A type has a handful of Musts and at least one Won't.

An older file whose comment names `design:product-context` has this same format.

## Legacy UX/User_Types.md

Convert it word for word: each `## UT-NN` section keeps every field and requirement row and gains a **Rank** line. The Baseline moves unchanged. `<!-- ux:last-ut: N -->` becomes `**Next user-type ID:** UT-<N+1>`. Drop the other `ux:` comments, the "Mapped features" blocks and the Index, which the rank table replaces.

On Apply, delete the old file, point every `User_Types` reference in the repo at `PRODUCT.md`, and list any other files in `UX/` without changing them.
