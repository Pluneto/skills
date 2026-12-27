---
name: wizard
description: Write an interactive bash script that walks a person through steps only they can do, such as provisioning, credentials, CI secrets, a third-party dashboard or a cutover.
---

# Wizard

The script opens each URL, says what to click and copy, and writes each value where it belongs. Leave out steps you can do yourself.

Copy [template.sh](template.sh) and replace the example below its `STAGES` marker. Never hand-edit the library above the marker. Set `TOTAL_STAGES`.

- **Find every value first** in the env files, compose and framework config, and each `secrets.*` and `vars.*` in `.github/workflows/`. Confirm the ordered stages with the user before writing.
- **Each stage** does one thing a stranger could follow. Check the docs or ask where you don't know the current screen; never invent a step.
- **Secrets** use `ask_secret`, so typing stays hidden. `set_secret` takes only what CI needs, under the exact name the workflow reads.
- **`confirm`** comes before anything that can't be undone.

Check it with `bash -n`, `shellcheck` and a read-through, not by running it: it waits for a person. Tell the user how to run it; commit it only if they want to keep it.
