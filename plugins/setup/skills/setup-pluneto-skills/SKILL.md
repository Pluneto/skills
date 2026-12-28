---
name: setup-pluneto-skills
description: Set up or repair the pluneto-skills plugins in the current repo (setup | repair).
argument-hint: "setup | repair"
disable-model-invocation: true
---

# Set up or repair pluneto-skills in this repo

End with the plugins the user wants installed and current, and with repo files that match them.

**Mode:** the argument, else **repair** when `.claude/settings.json` already enables a `*@pluneto-skills` plugin, else **setup**. Say which.

Both modes look first, show every change as one list, and write only after one yes. A later change that wasn't on the list needs its own yes. User-scope changes affect every repo: say so in the list. Run from the repo root.

**Where facts come from**
- `claude plugin list --json` shows what is installed. An entry applies to this repo when its scope is `user` or its `projectPath` is this repo. User-invoked skills never appear in the model's skill list, so that list proves nothing. A claude.ai copy (`<name>@synced`) doesn't load beside the installed plugin, so it is no duplicate.
- `claude plugin marketplace list --json` gives the marketplace's `installLocation`. Its `.claude-plugin/marketplace.json` names the plugins, each `plugins/<plugin>/.claude-plugin/plugin.json` the version and skills, and `archive/` the retired skills.

## Setup

1. **Plugins.** Ask which ones this repo should have, one line each, marking those present. Recommend `workflow` and `engineering` for a code repo, plus `t3code` on T3 Code (its `delegate_task` or `t3_thread_launch` tool is there). `benchmark` needs Linux or WSL2.
2. **With `workflow`:** settle the issue tracker as [tracker.md](tracker.md) says. If `env.CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS` is unset in the user settings (`~/.claude/settings.json`, or under `$CLAUDE_CONFIG_DIR`), offer agent teams, recommending no: agents can debate directly, but it is experimental, costs more tokens, lets Claude start teammates unasked, works only in interactive sessions and applies to every repo. Any value there is the user's choice.
3. **Apply** after the yes:
   - `claude plugin marketplace add Pluneto/skills --scope project`, so a fresh clone is prompted, unless pinned already.
   - `claude plugin install <plugin>@pluneto-skills --scope project` for each plugin.
   - With `workflow`: `plans/archive/.gitkeep`, the tracker doc and its labels. On a yes to agent teams, `"CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1"` under `env` in the user settings, never the repo's. If the write is refused, give the user the line.
   - The CLAUDE.md block.
4. Run the repair checks, then tell the user to run `/reload-plugins`.

## Repair

Run every check and show one table: check, status, fix. After the yes, fix in this order and check again. When check 2 or 4 fails, the yes also covers updating plugins and rewriting the block to match, since the refreshed marketplace changes what both should be. If `setup` itself was updated, this text is the old one: ask the user to run `/reload-plugins` and repair again.

| # | Passes when | Fix |
|---|---|---|
| 1 | `pluneto-skills` is a registered marketplace, and pinned in `.claude/settings.json` (`extraKnownMarketplaces.pluneto-skills`) | `claude plugin marketplace add Pluneto/skills`, and again with `--scope project` for the pin |
| 2 | `git -C <installLocation> rev-parse HEAD` equals `git ls-remote https://github.com/Pluneto/skills HEAD` | `claude plugin marketplace update pluneto-skills` |
| 3 | Every plugin set to `true` in `enabledPlugins` of `.claude/settings.json` and `.claude/settings.local.json`, from any marketplace, has an installed entry that applies here. Claude Code silently loads nothing otherwise | `claude plugin install <id> --scope project` (`local` if it came from `settings.local.json`) |
| 4 | Each `*@pluneto-skills` entry that applies here has the marketplace's version | `claude plugin update <id>` |
| 5 | No removed plugin is enabled or installed here or at user scope: `ux@pluneto-skills` (now `design`), `pin@pluneto-skills`, `cli-host@pluneto-skills` and `mattpocock-skills@*` (its skills ship in these plugins) | `claude plugin uninstall <id> --scope <its scope>`. Enabled but not installed: `claude plugin disable <id> --scope <that file's scope>`, because uninstall fails there. For `ux`, then install `design` at the same scope |
| 6 | No second copy of an enabled or retired skill in `~/.claude/skills/<name>`, `~/.claude/skills/synced/*/<name>` or `.claude/skills/<name>`. Compare descriptions: the same or nearly so is a copy, a different one is an unrelated skill with the same name, reported and left alone | User copy: move it to `~/.claude/skills-backup/<YYYY-MM-DD>/`. `synced` copy: the user deletes it in claude.ai under Customize → Skills. Repo copy: ask, the repo may depend on it |
| 7 | No instruction file of the repo (CLAUDE.md, AGENTS.md, `docs/agents/`, `CODING_STANDARDS.md`, `.claude/`) names a removed skill outside the block | Use the new home from **Removed skills**. Leave plans and history alone |
| 8 | The CLAUDE.md block exists once, in the right file, with exactly the plugins that apply here and their skills | Write it there and remove other copies |
| 9 | With `workflow`: `plans/archive/` exists | Create `plans/archive/.gitkeep` |
| 10 | `docs/agents/issue-tracker.md`, if present, passes the checks in [tracker.md](tracker.md) | As it says |

Report as optional, not as a failure, and install or write only what the user picks: `engineering` in a code repo that has `workflow` (pr, codebase-design); `t3code` at `workflow`'s scope when the session runs on T3 Code (dispatch and t3-orchestration live there); a tracker doc when `workflow` has none (build-this then uses built-in defaults).

### Removed skills

| Old name | Now |
|---|---|
| review-changes | `workflow:review-this`, asked for one pass (its default edits the code) |
| improve-codebase-architecture, domain-modeling | `engineering:codebase-design` |
| product-context | `design:design-review` |
| skill-ozempic, writing-for-agents | `skill-tools:skill-updater` |
| which-skill, use-available-skills, diagnosing-bugs, tdd, prototype, research-this | nothing: remove the mention |
| solve-this | `workflow:build-this` |
| handoff, to-questionnaire, to-tickets, wayfinder | nothing: remove the mention |

## CLAUDE.md block

It goes in `CLAUDE.md`, or in `AGENTS.md` when there is no `CLAUDE.md` or it only imports `@AGENTS.md`. With neither, create `CLAUDE.md`. Put it under `## Agent skills` (added at the end if missing), replacing any earlier `### pluneto-skills` block:

```markdown
### pluneto-skills

Installed here:
- `<plugin>`: <its skills, comma-separated>

Plans go in `plans/`, finished ones in `plans/archive/`. Missing or stale skills: run `/setup:setup-pluneto-skills repair`.
```

One line per pluneto-skills plugin that applies here, `setup` at user scope included, with the folder names from its `plugin.json` `skills` array, alphabetical. Without `workflow`, leave out the plans sentence.
