---
name: which-skill
description: Ask which skill or flow fits your situation. A router over the pluneto-skills plugins.
disable-model-invocation: true
---

# Which skill

Answer the user's situation with the one or two skills that fit, the flow they sit on, and the plugin each lives in. Before stating what a skill does or recommending a step be skipped, read that skill's SKILL.md: these summaries are for orientation. A skill whose plugin isn't installed is still worth naming, with the plugin to install.

A **flow** is a path through the skills. Most work travels the **main flow**; **on-ramps** generate work that merges onto it; the rest is standalone or a vocabulary layer underneath.

## The main flow: goal → shipped (workflow, design, engineering)

1. **`/plan-this`** (workflow) deepens the goal the way a top professional would, researches what already exists (research-this), interviews you over a design tree (interview), has another provider review the plan unless you said to skip it (review-this), and ends with a plan of milestones and checks: saved as a file, handed straight to build-this, or both.
2. **Design** (design) runs inside the flow on goals with users, a UI, a bot or an API. While planning, plan-this runs **product-context** (drafts `PRODUCT.md`: the repo's ranked user-types with MoSCoW needs under permanent IDs; converts a legacy `UX/User_Types.md`) and **design-review** (critiques backend, API contracts, UI and accessibility, UX copy, chat bots, user-type coverage); their Open questions join the interview and their checks land in the milestones' Done when. While building, use-available-skills matches **ui-craft** (UI that looks deliberate: theme first, states, accessibility, no AI-generated tells) to UI milestones. Each also runs alone, e.g. `/design:design-review` on any plan or system.
3. **Branch: is this a multi-session build?**
   - **No** (the usual case) → **`/build-this`** works the plan milestone by milestone; it owns the build: it chooses its own route and delegation, logs progress in the plan file so long builds can resume, and interviews you before the next milestone only when a deviation needs a decision that is yours.
   - **Yes** → **`/to-tickets`** (workflow) splits the saved plan into tracer-bullet tickets with blocking edges (local files under `plans/<feature>/tickets/`, or GitHub Issues, as the repo's tracker doc says), then **`/build-this`** works the tickets in blocker order, one session or several. Running them **in parallel** is a host plugin's job (see Host plugins).
4. While building, code gets written test-first with **tdd** (engineering) when the milestone calls for it, and build-this closes with **review-changes** (engineering): a two-axis review (Standards from `CODING_STANDARDS.md`, Spec from the plan or ticket) of the diff, and for builds where a miss is costly **review-this** (workflow): a reviewer from the other provider grills the build against the plan, round after round until it approves. Use **`/review-changes`** on its own to review any branch or PR since a fixed point. **pr** (engineering) shapes the PR body when the work goes up as a pull request.
5. **`/reflect`** (skill-tools) closes the loop, in the same session: it finds what caused friction and applies up to five lean fixes to notes, skills, checks or coding standards, so the next build starts further ahead.

**Design questions on paper won't settle?** Detour through **`/prototype`** (engineering): throwaway code that answers one question (a state model, a UI), captured into the plan or ticket.

## On-ramps

- **Something's broken** → **diagnosing-bugs** (engineering). For the hard ones: it builds a tight feedback loop that goes red on this bug before theorising, then fixes with a regression test. Afterwards, `/reflect` asks what would have prevented it.
- **A huge, foggy effort, too big for one session** → **`/wayfinder`** (workflow). It charts a map of decision tickets (interview, research, prototype) and resolves them one at a time. When the map clears it hands off to `/plan-this`, which keeps the map's decisions and plans only the gaps. Save it for efforts you can't hold in one session; a well-scoped feature goes straight to `/plan-this`.
- **A rough idea, not ready to plan** → say "note this idea": on a GitHub tracker it files a `draft` issue. `/plan-this issues <n…>` later plans drafts (the plan goes on the issue, labelled `planned`) and `/to-tickets <n>` splits it into sub-issue tickets; tickets labelled `priority:high` are worked first, `priority:low` last.
- **Is there already a tool for this? / what's true about X?** → **research-this** (workflow): a sourced Adopt / Extend / Build verdict, or in facts mode a cited Markdown file from primary sources.

## Codebase health (engineering)

- **`/improve-codebase-architecture`** surveys the codebase for deepening opportunities on its own and reports verified, ranked candidates with the top one designed; the result is a goal to take into `/plan-this`.
- **codebase-design** is the deep-module vocabulary (module, interface, depth, seam, adapter) for designing a module's shape. tdd and improve-codebase-architecture both speak it.
- **domain-modeling** sharpens the project's domain language: challenge a fuzzy term, keep `GLOSSARY.md` clean, record a hard-to-reverse decision as an ADR.

## Standalone (workflow)

- **interview**: the design-tree interview on its own. Say "grill me" on any plan, decision or idea, with or without a repo.
- **review-this**: grill a diff, plan or implementation with another model (Codex from Claude, Claude from Codex), round after round until it approves. review-changes is the one-pass review.
- **`/to-questionnaire`**: when the blocker is in **someone else's** head, it writes them a questionnaire aimed at the gap. What comes back feeds `/plan-this`.
- **wizard**: for steps only a human can take (provisioning, credentials, CI secrets, a third-party dashboard): an interactive bash script that walks through them. The agent reaches for it when it hits such a wall.
- **`/handoff`**: a portable Markdown file to continue in another harness, directory or with a colleague.
- **use-available-skills**: decides, on evidence, which other skills are worth loading for a task. plan-this and build-this run it themselves.

## Writing skills (skill-tools)

- **writing-for-agents**: the reference for anything an agent reads: skills, AGENTS.md, CLAUDE.md.
- **skill-updater**: change or fix an existing skill and deliver it the right way (commit and push for a marketplace clone).
- **`/skill-ozempic`**: slim a bloated skill, cut by cut, with you approving each.

## Choosing a model (benchmark)

- **`/benchmark:setup`**: once per project, and again when its work changes. Drafts six tasks from the project's own history, proves they are fair, asks for one approval and starts.
- **`/benchmark:run`**: a new model came out, tasks were added or a run was interrupted. Runs only what is missing and ranks models and effort levels by quality, then speed, then tokens. It can write the result into CLAUDE.md for agents that pick sub-agent models.

## Phase boundaries

At the boundary between two phases (planning → building, building → review) choose: continue, `/clear`, `/handoff`, a subagent, or `/compact`, in that order of preference. Read [PHASE-BOUNDARIES.md](PHASE-BOUNDARIES.md) for the ordered questions. Within one long build, build-this can keep context small by giving each milestone a fresh sub-agent; it also offers a handoff file at each check-in.

## Host plugins

A plugin for one harness adds what only that harness can do: how to start and wait on child agents there, and running tickets in parallel with worker agents. Its skills build on the workflow skills and are listed in the marketplace README, not here. When one is installed, build-this, research-this and review-this follow its orchestration skill.

## Precondition

**`/setup:setup-pluneto-skills`** (setup, installed once at user scope): installs and repairs the plugins in a repo, configures the tracker (GitHub Issues or local `plans/` files) and writes the CLAUDE.md block.
