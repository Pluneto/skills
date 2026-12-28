---
name: codebase-design
description: "Design deep modules, survey a codebase for refactors worth doing, or keep GLOSSARY.md and ADRs. Use for module interfaces, seams, architecture and domain terms."
---

# Codebase design

Aim for **deep modules**: a lot of behaviour behind a small interface, at a clean seam, tested through that interface.

- **Asked to find what to improve** in a codebase: follow [survey.md](survey.md).
- **Settling a domain term, or writing `GLOSSARY.md` or an ADR**: follow [domain.md](domain.md).

## Vocabulary

Use these terms exactly, in designs, reports and names, because other skills and reports share them.

- **Module**: anything with an interface and an implementation, at any scale: function, class, package, or a slice through the tiers. _Avoid_: unit, component, service.
- **Interface**: everything a caller must know to use the module: the type signature, and also invariants, ordering, error modes, required configuration and performance. _Avoid_: API, signature.
- **Implementation**: the code inside a module.
- **Depth**: how much behaviour a caller or test gets per unit of interface they must learn. **Deep** is much behaviour behind a small interface; **shallow** is an interface nearly as complex as the implementation. It is not a ratio of lines, which would reward padding.
- **Seam**: a place where behaviour can be altered without editing in that place; where a module's interface lives. Where it goes is its own decision, apart from what sits behind it. _Avoid_: boundary.
- **Adapter**: a concrete thing that satisfies an interface at a seam, whatever its size. A Postgres repo and an in-memory fake are both adapters.
- **Leverage**: what callers get from depth: one implementation pays back across many call sites and tests.
- **Locality**: what maintainers get from depth: changes, bugs and knowledge sit in one place.

## Tests for a design

- **Deletion test.** Imagine the module gone. If the complexity vanishes, it was a pass-through; if it reappears across callers, the module earns its keep.
- **The interface is the test surface.** Wanting to test past it means the module has the wrong shape.
- **Two adapters make a seam.** With one, it is only indirection; a seam is real when something varies across it, typically production and test. Code you can run in tests (in memory, or a stand-in such as PGlite) needs no adapter; a remote service does.
- **Design it twice.** When an interface's shape is open, work out designs that differ in kind, each without sight of the others, and compare them on depth, locality and seam placement.
- **Replace, don't layer.** After deepening, test at the new interface and delete the old tests of the shallow modules it covers.
