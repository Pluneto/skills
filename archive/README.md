# archive

Retired skills, kept for reference. Nothing here is published: the marketplace lists only `plugins/`, and each archived `SKILL.md` carries `metadata.internal: true` so skills.sh skips it too.

To restore a skill: `git mv archive/<name> plugins/<plugin>/skills/<name>`, remove the `metadata.internal` line from its frontmatter, bump the plugin and run `scripts/build-marketplace`. Expect to update it first: the other skills moved on after it was archived.

| Skill | Archived | Was in | Why |
|---|---|---|---|
| solve-this | 2026-11-16 | workflow 1.15.1 | Autopilot wrapper over plan-this and build-this; build-this now owns the build itself |
| to-questionnaire | 2026-12-23 | workflow 2.3.5 | Not used |
| handoff | 2026-12-23 | workflow 2.3.5 | Not used |
| to-tickets | 2026-12-23 | workflow 2.3.5 | Not used. Restoring also needs the pointers to it in plan-this and the tracker docs |
| wayfinder | 2026-12-23 | workflow 2.3.5 | Not used. Restoring also needs its labels and the "Wayfinding operations" section in the tracker docs |
| which-skill | 2026-12-27 | workflow 3.1.0 | A model picks from the skill descriptions by itself |
| use-available-skills | 2026-12-27 | workflow 3.1.0 | Same. Its fact about skill names in a sub-agent's brief moved to build-this |
| diagnosing-bugs | 2026-12-27 | engineering 1.1.2 | Textbook debugging. Its rule on hiding secrets moved to build-this |
| review-changes | 2026-12-27 | engineering 1.1.2 | Now the one-pass mode of review-this |
| improve-codebase-architecture | 2026-12-27 | engineering 1.1.2 | Now the survey in codebase-design |
| domain-modeling | 2026-12-27 | engineering 1.1.2 | Now the GLOSSARY.md and ADR part of codebase-design |
| product-context | 2026-12-27 | design 2.0.2 | Now the PRODUCT.md part of design-review |
| skill-ozempic | 2026-12-27 | skill-tools 1.0.3 | Now "Slim down" in skill-updater |
| writing-for-agents | 2026-12-27 | skill-tools 1.0.3 | What a model gets wrong moved to skill-updater |
| tdd | 2026-12-27 | engineering 1.1.2 | Opus 5.6 passes both its tests 3 of 3 without it. The text here is the shorter rewrite that was tested; the tests are in its `evals/` |
| prototype | 2026-12-27 | engineering 1.1.2 | Same |
| research-this | 2026-12-28 | workflow 4.0.0 | Opus 5.6 passes its two tests without it (5 of 5 runs). plan-this keeps the look at what exists; the tests are in its `evals/` |
