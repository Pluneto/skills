---
name: ui-craft
description: "Build, restyle or critique UI so it looks deliberate, not AI-generated: dashboards, tables, landing pages, chat. Use when an app should look professional."
argument-hint: "[path or description of the UI]"
---

# UI craft

First read the existing theme or tokens, component library, `DESIGN.md` and a few real pages, and build with them. Add a token only when nothing fits, and name it.

## Taste

- One inline SVG icon set that really renders. Emoji as icons is the loudest sign of generated UI.
- A small palette where each colour means something and the loudest is kept for what is urgent. Chart series use clearly different hues.
- Every element gives an insight or an action. A summary number lives on one page.
- Simplify by tucking away, never by removing: search, sort and filter keep working. A growing collection is a list, not cards.
- The main action is visible with a label, secondary ones appear on hover or focus, rare ones in a menu. Small features open in a popover or drawer.
- Every icon-only button has a tooltip. Every view has empty, loading and error states.
- Form follows the data: categories as chips, numbers right-aligned in tabular figures, long text cut with the full value on hover, inactive rows dimmed, people with avatars, history as a timeline or chart, a missing value as a muted mark. A key chart says what it means and what to do next.
- Landing pages: one message and one main action per screen, real product graphics, and each higher price tier says what it adds.
- One moment worth a screenshot, off critical data: playful for consumers, one signature visual at most for business, none for internal tools.

## Accessibility

WCAG 2.2 AA is the floor: every task works by keyboard, touch and screen reader, at 320 px wide. Often missed: hover-only actions with no focus or touch route, contrast on chips and dimmed rows, status by colour alone.

## Report

After a build: assumptions, tokens added, what you left out on purpose. After a critique: findings as Blocker, Major or Minor, each with a fix. The user's choices, such as a visible change of look, end it as `### Open questions`: numbered, recommended option first, a pro and a con each. A calling skill gets them back open. With neither a caller nor a user to answer, take the recommended option and note `Assumed: <choice> (<why>)`.
