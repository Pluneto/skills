---
name: tdd
description: "Build a feature or fix a bug test-first, red then green. Use for \"TDD\", \"test-first\" or \"red-green-refactor\"."
metadata:
  internal: true
---

# Test-driven development

- **Failing test first.** See one test fail for the reason you expect, then write just enough code to pass, one behaviour at a time: tests written in bulk check imagined behaviour.
- **Test at public interfaces**, the ones the plan, ticket or user names. None named: agree them with the user before writing tests, with what each catches and misses. During a build or with no user, choose and report them as an assumption.
- **Expected values come from an independent source**: the spec, a worked example, a known literal. A value computed the way the code computes it can't disagree with the code.
- **Mock only what you don't control**, and check results through the interface, not the database behind it.
- **Refactor only when the next test needs it.** Report wider clean-up instead of doing it.
- Name tests in the terms of `GLOSSARY.md` if there is one.
