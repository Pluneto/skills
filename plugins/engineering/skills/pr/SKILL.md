---
name: pr
description: "Write a pull request body: summary, before and after evidence, merge danger. Use when opening or describing a PR."
---

Fill in this template, with no preamble, little prose, and the terms of `GLOSSARY.md` if there is one:

```markdown
Fixes #<n>

## Summary

<diagram, diff-sketch, or tree>

## Evidence

- **Before:** <screenshot/output/failing test run>
  **After:** <screenshot/output/passing test run>

## Merge Danger

**Door:** <one-way or two-way>

<optional: description>

**Blast Radius:** <one-word description>

<optional: potential ramifications of merge>
```

- **Fixes**: one line per tracked issue, since merging closes it; none without an issue.
- **Summary**: the smallest view that makes the point: pseudocode, a call or file tree, Mermaid, or a `diff` of one.
- **Evidence**: from something that really ran; screenshots for a visual change. Say what was not run.
- **Door**: one-way when merging destroys data or is hard to reverse.
- **Blast Radius**: include everyone downstream.
