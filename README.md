# pluneto-skills

An agent-skills marketplace: plan-then-build workflows, engineering practice, skill authoring, and design and UX reviews. Built for Claude Code; the same files install in Codex, GitHub Copilot and, through skills.sh, other agents. Every plugin is plain Markdown instructions (plus a bash template in `wizard`), with these exceptions: `t3code` also ships compaction hooks (one Python 3 script, no dependencies) and `benchmark` ships its runner (one Python 3 script, no Python packages; it needs `bubblewrap` and `socat`). No MCP servers or binaries.

## Plugins

| Plugin | Skills | Install |
|---|---|---|
| `workflow` | plan-this, interview, option-debate, build-this, review-this, wizard. Host-neutral: any repo, any harness, code or not | per project |
| `t3code` | t3-orchestration, dispatch (`/dispatch`). Only for [T3 Code](https://github.com/t3dotgg/t3code); depends on `workflow`, which installs with it | per project or user scope, on T3 Code |
| `engineering` | pr, codebase-design | per project |
| `skill-tools` | skill-updater, reflect | per project |
| `benchmark` | setup (`/benchmark:setup`), run (`/benchmark:run`), both user-invoked only. Finds out which Claude model and effort level works best on a project's own tasks. Setup drafts six tasks from the git history, proves each is fair and asks for one approval; run starts with the fastest models at low effort, steps up only while the quality is not good enough, does each task once per setup, and ranks by quality, then speed, then cost (`--prefer cost` puts cost before speed in both); later runs fill in what is missing (a new model, new tasks, an interrupted run). Attempts run on clean copies inside Claude Code's sandbox, on your normal login, and use up your plan's limits. Tasks and scores live in the project's `benchmark/` folder. Claude Code on Linux or WSL2 only | user scope, or per project |
| `design` | design-review, ui-craft | per project |
| `experimental` | Skills under test. Listed in the marketplace only while it holds one (currently none); see [plugins/experimental](plugins/experimental/README.md) | when you want to try them |
| `setup` | setup-pluneto-skills (`/setup:setup-pluneto-skills`, user-invoked only) | user scope, once per machine |

The skills say what a result must be, which limits hold and which formats other tools read. How to get there is the model's choice. The main flow is `/plan-this` → `/build-this` → `/reflect`. build-this owns the build: it chooses its own route (keeping the plan's parallel work table), proves each milestone with its check, keeps a live-state file outside the working tree so a context compaction loses nothing it needs, and interviews you before the next milestone only when a deviation needs a decision that is yours. A long plan resumes from its Build log in a later session, and on T3 Code `/dispatch` (t3code) takes ownership of tickets and finishes them with parallel workers. Retired skills live in [archive/](archive/README.md), unpublished. On a GitHub tracker, "note this idea" files a `draft` issue, `/plan-this issues <n>` plans it (`planned`) and `/build-this <n>` builds it; issues are worked `priority:high` first and `priority:low` last.

## Install

Pick **one** route per agent: installing both a plugin and skills.sh copies gives you every skill twice.

**Claude Code**

```bash
# once per machine
claude plugin marketplace add Pluneto/skills
claude plugin install setup@pluneto-skills --scope user

# per repo
claude plugin install workflow@pluneto-skills --scope project   # likewise engineering, skill-tools, design
# then in Claude Code: /setup:setup-pluneto-skills   (setup or repair)
```

Inside a session the same works as `/plugin marketplace add Pluneto/skills`. No GitHub credentials are needed; on a machine without a GitHub SSH key, set `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1` if adding fails. Auto-update is off for third-party marketplaces: turn it on in `/plugin` → Marketplaces → pluneto-skills → Enable auto-update, or run `claude plugin marketplace update pluneto-skills` now and then.

**Codex**

```bash
codex plugin marketplace add Pluneto/skills
codex plugin add workflow@pluneto-skills   # likewise engineering, skill-tools, design
```

Updates itself at startup.

**GitHub Copilot (CLI and VS Code)**

```bash
copilot plugin marketplace add Pluneto/skills
copilot plugin install workflow@pluneto-skills   # likewise engineering, skill-tools, design
```

To update automatically, set `"autoUpdate": true` once for the `pluneto-skills` entry under `extraKnownMarketplaces` in `~/.copilot/settings.json`. In VS Code, run **Chat: Install Plugin From Source** with `https://github.com/Pluneto/skills`.

**Every other agent (skills.sh, manual updates)**

```bash
npx skills@latest add Pluneto/skills -a <agent>   # omit -a to choose
```

Update with `npx skills@latest update`, and re-run `add` to pick up new skills.

Codex and Copilot read the same `.claude-plugin/` manifests. This repo uses the layout Matt Pocock verified on Codex 0.161.0 and Copilot CLI (explicit `skills` lists, `agents/openai.yaml` per skill, no symlinks), but nobody has run these two routes against this repo yet. `setup` is Claude Code only.

Plugins run with your permissions and skills enter the agent's context, so read what you install.

### Twelve skills removed in workflow 4.0

29 skills became 17 (workflow 4.0, engineering 2.0, design 3.0, skill-tools 2.0). Updating the plugins removes the old names; `/setup:setup-pluneto-skills repair` then fixes the names a repo's own files still use.

| Old | Now |
|---|---|
| `/engineering:review-changes` | `/workflow:review-this`, asked for one pass |
| `/engineering:improve-codebase-architecture`, `/engineering:domain-modeling` | `/engineering:codebase-design` |
| `/design:product-context` | `/design:design-review` |
| `/skill-tools:skill-ozempic`, `/skill-tools:writing-for-agents` | `/skill-tools:skill-updater` |
| `/workflow:which-skill`, `/workflow:use-available-skills`, `/workflow:research-this`, `/engineering:diagnosing-bugs`, `/engineering:tdd`, `/engineering:prototype` | archived, the model does this by itself |

### Moving to workflow 2.0

`workflow` 2.0.0 is host-neutral, so three skills left it: `dispatch` and `t3-orchestration` moved to the new `t3code` plugin, and `solve-this` was archived (build-this now owns the build without the opening questions). Updating `workflow` removes them, with no notice in the app. On T3 Code:

1. `claude plugin marketplace update pluneto-skills`
2. `claude plugin install t3code@pluneto-skills` at the scope `workflow` has (it pulls in `workflow`)
3. in each repo, `/setup:setup-pluneto-skills repair` refreshes the CLAUDE.md block and offers `t3code`.

A tracker doc's **Model tiers** field is no longer read; delete the line.

### Moving from the old layout

The `ux` plugin was merged into `design`, and mattpocock-skills is now vendored here. In each repo that used them:

1. `claude plugin marketplace update pluneto-skills`
2. install the new plugins where wanted (`design` where `ux` was enabled, `engineering`)
3. run `/setup:setup-pluneto-skills repair`: it replaces `ux` with `design`, offers `engineering`, and flags an installed `mattpocock-skills` as a duplicate to uninstall.

## Edit a skill

1. Edit `plugins/<plugin>/skills/<skill>/SKILL.md` (copy files in; symlinks are rejected). A new skill also needs `agents/openai.yaml`. New skills start in `plugins/experimental`; retired ones move to `archive/`.
2. Bump the plugin's version: `scripts/bump <plugin>` (patch; pass `minor` or `major` for bigger changes). Installed copies only update when the version changes, and `scripts/validate` fails if a plugin changed since `origin/main` without a bump.
3. Run `scripts/build-marketplace` (it regenerates `.claude-plugin/marketplace.json` and each plugin's `skills` list), stage everything, then commit to `main` and push. The pre-commit hook refuses unstaged or untracked changes under `.claude-plugin/`, `plugins/` and `scripts/` (so it checks exactly what is committed), fails if the generated files are out of date, and runs `scripts/validate`.

New plugin: add `plugins/<name>/.claude-plugin/plugin.json` (`name`, `version`, `description`, `author`, `license`) and a `skills/` folder.

After cloning, enable the hook: `git config core.hooksPath scripts/hooks` (needs `claude` and Python 3 with PyYAML). The hook also refuses commits whose author or committer email is not a GitHub noreply address, so a personal address never lands in public history: `git config user.email <id>+<user>@users.noreply.github.com`.

## Scripts

- `scripts/build-marketplace`: regenerates the marketplace file and each plugin.json's `skills` list (a plugin with neither skills nor `hooks/hooks.json` is left out), and checks skill frontmatter (valid YAML, `name` matches the folder, `description` present) and that there are no symlinks. It writes nothing when a check fails; `--check` writes nothing and fails when a generated file is out of date.
- `scripts/validate`: `claude plugin validate --strict` on the marketplace and every plugin, plus the repo's checks: versions bumped (untracked files count as changes), `agents/openai.yaml` matching each skill's invocation, licences kept on vendored skills, no host names under `plugins/workflow` (`HOST_TERMS` in the script), generated files current (`build-marketplace --check`), the compaction hooks' unit tests, the benchmark runner's unit tests, and dispatch's Main health command passing its fixtures (`scripts/test-main-health`, needs bash and jq).
- `scripts/test-main-health [file]`: runs the command in t3code's `dispatch/main-health.md` (or `file`'s first `sh` block) against fixture `gh` output for each red, pending and green case.
- `scripts/plan-test`: shows whether plan-this and build-this earn their place. It plans and builds the sample projects in `evals/goals` without skills, with workflow 3.1.0 and with this checkout, scores each with hidden tests and a blind Codex judge, and stops at a spending limit. For another model: `scripts/plan-test run --arms none,current,new --model <id> --out <file>`, then `judge` and `report` with the same options. It makes real, paid model calls; `check` makes none.
- `scripts/bump`: bumps a plugin's version.
- `plugins/benchmark/scripts/bench.py`: the benchmark runner behind both benchmark skills (`check`, `draft`, `validate`, `plan`, `run`, `report`; each has `--help`). Its tests in `plugins/benchmark/tests` use a stand-in `claude` and `bwrap`, so they cost nothing and run anywhere.
- `plugins/t3code/evals/compaction_replay.py`: replays a long Claude Code session through `/compact`, with and without t3code's hooks and a live-state file, and scores fixed probe questions (run once by hand, not in CI; it spends model tokens). `scan TRANSCRIPT --min-tokens N` lists clean cut points; `run --transcript T --cutoff-line N --repo R --commit C --probes P --out DIR --plugin-dir plugins/t3code --trial baseline --trial ours:STATE_FILE` forks the transcript into a throwaway detached worktree per trial and prints the score table. The probes file, the state file and the output hold a session's content: keep them out of repositories. See the script's docstring for formats.
- `scripts/measure-context`: estimates always-on skill tokens outside any project (see `docs/baseline.md`); `scripts/measure-skills <plugin-dir>...` does the same for plugin folders.

## Licence

MIT, see [LICENSE](LICENSE). Many skills are adapted from [mattpocock/skills](https://github.com/mattpocock/skills) 1.3.1 (MIT, (c) 2026 Matt Pocock; his notice is kept in each copied folder, including those now in `archive/`): handoff, wayfinder, to-tickets, to-questionnaire, wizard, which-skill, writing-for-agents (parts now in skill-updater), setup-pluneto-skills (from setup-matt-pocock-skills), the one-pass mode of review-this and every `engineering` skill. `docs/merge-map.md` lists what came from where. `engineering/skills/pr` also credits Dex Horthy and carries HumanLayer's MIT licence for the part it adapts (see its `CREDITS.md`). Anthropic's source-available skills (docx, pdf, pptx, xlsx, …) are deliberately not included.
