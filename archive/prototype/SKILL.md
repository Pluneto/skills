---
name: prototype
description: "Build a throwaway prototype to answer a design question: does this logic or state model feel right, or what should this UI look like."
metadata:
  internal: true
---

# Prototype

Throwaway code that answers one question, shown on the prototype itself.

- **Does this logic feel right?** One self-contained HTML file that opens by double-click and speaks the user's language, not the code's: the whole state, a button per action, and guided scenarios that include awkward and illegal cases. The logic is a pure module the build can lift out.
- **What should this look like?** A few variants on the real route with its real data, switched by `?variant=` and a floating bar that production builds hide. They differ in structure, not colour. A new route only when no page could host them.

Mark it as a prototype in its name. No tests, polish or real writes: state lives in memory, or in a scratch store named "PROTOTYPE, wipe me".

Once answered, record the question and verdict in the plan or ticket it came from; the real version is the build's job. Offer to keep the prototype on a throwaway branch (on a yes, commit only its own files there and link it from the plan). Then remove it from the working tree.
