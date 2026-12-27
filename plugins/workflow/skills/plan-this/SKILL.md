---
name: "plan-this"
description: Turn a goal into an agreed implementation plan in plans/, without building it. Use for "plan this", "help me plan" or draft issues ("issues 12 14"); offer it in one line for a big goal with no plan.
---

# Plan this

Write only a plan: **deeper, not bigger**, and buildable from the file alone. Spend effort where a wrong guess would change the result; a small goal gets a short plan. For `issues <n…>`, read [draft-issues.md](draft-issues.md) first.

**Unattended** (the caller says there is no user to ask): ask nothing, record each recommended answer as an *unattended default*, still get the outside review, save the plan and stop. If the request has two readings, plan the likelier and name the other first under assumptions.

## A good plan

- **Deepens the goal.** What would a top professional do that the user didn't ask for: a step amateurs skip, the rawest source, the proper method, an outside check? Rewrite the goal with that and every restriction in it, and get it accepted before planning details. A restriction in the way is a question, never quietly overridden.
- **Tests against the real consumer.** How outside software behaves comes from its own docs or source; try a doubtful claim in a scratch copy. Check output by the receiving tool's own rules, not a lenient stand-in.
- **Leaves real decisions to the user:** choices they would notice or find costly to reverse. Look up facts; list the rest as defaults. For each limit or rule the user didn't ask for, say what it stops, how it could be bypassed, and how someone it locks out gets back in. Code follows KISS, and SOLID when object-oriented.
- **Has checkable milestones,** one for a simple goal. Each states its outcome and a **Done when**: a command or observation that covers all the plan promises, failures included, through the real entry point (command, request, page), and fails if the behaviour is missing.
- **Runs parts in parallel.** Children build parts that don't need each other and share no file, unless one is only a few lines. Name the files each owns and the names, signatures and errors they must agree on.

## Other skills

Load one only when it will change the plan; do the part yourself if it isn't installed.

- **interview**: decisions are open and a user is there.
- **research-this**: a choice depends on what exists, or on facts a few lookups won't settle.
- **option-debate**: a costly decision has several real options.
- **design-review**: something people or systems use has an open design. Its Open questions go to the user, its Checks into Done when, a drafted `PRODUCT.md` into the first milestone.

## Before it is agreed

1. **Outside review**, unless the user said to skip it: **review-this** on the draft (`plan.md` in a fresh `mktemp -d`) as a plan, with the user's original words as the intent. Without it, a fresh read-only sub-agent. Fix what holds up, ask the user about changed decisions, and drop what the goal doesn't need.
2. **A plain yes.** Summarise the plan and what the review changed, and ask whether it matches. Nothing is built before a plain yes; a change reopens what it touches. Save it, then offer to build now (**build-this** with its path).

## The file

`plans/plan-<short-topic>.md` in the project (with no project, send it as a file). A title, then:

*Created <date> with /plan-this. Attach this file to a Claude chat and run /build-this (or say "build this plan") to continue.*

- **Goal:** the request word for word, the accepted goal, **Constraints**, **Plan review** (who, outcome, changes, or "not run").
- **How we'll know it worked:** outside checks.
- **Decisions:** `# | Decision | Choice | Why`, rejected options included, then defaults.
- **Needs from you:** *needed early* with the milestone it blocks, or *can wait* with its placeholder. Include tools a check needs and this machine lacks (a browser).
- **Work plan**, for more than one part: `Step | Mode | Owner files | Depends on | Check that proves it is done`. Mode is **sequential**, **subagent**, or **agent team** (parts that must challenge each other, with the token cost).
- **Steps:** the milestones. Add a **Skills:** line only for an installed skill whose method the builder would miss.
- **Risks and assumptions.**
