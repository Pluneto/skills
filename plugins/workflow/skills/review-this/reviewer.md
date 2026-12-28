# Reviewer

`$dir` is the run's temp folder, `$repo` the absolute path of the repository, or of the redacted copy when there is one: write both in, since a new shell loses variables. The commands use the other provider's newest model at effort `medium`; a model or effort the user names replaces them. Report what really ran.

A run **failed** when it exits non-zero (124 is the timeout), or its reply is empty or has no `VERDICT:` line. Then use the sub-agent, without retrying a blocked connection.

## Codex (when you are Claude and `codex` is on PATH)

```
(set -o pipefail; timeout 30 codex debug models | jq -r '.models[].slug' | grep -E '^gpt-[0-9.]+-sol$' | sort -V | tail -1) > "$dir/model"
timeout 900 codex exec --skip-git-repo-check -s read-only -C "$repo" -m "$(cat "$dir/model")" -c 'model_reasoning_effort="medium"' -c 'mcp_servers={}' --disable multi_agent --json -o "$dir/r1.md" - < "$dir/in1.md" > "$dir/e1.jsonl"
jq -r 'select(.type=="thread.started").thread_id' "$dir/e1.jsonl" | head -1 > "$dir/session"
```

The reply is the `-o` file. Later rounds resume the session; `resume` takes neither `-s` nor `-C`:

```
cd "$repo" && timeout 900 codex exec resume "$(cat "$dir/session")" --skip-git-repo-check -m "$(cat "$dir/model")" -c 'sandbox_mode="read-only"' -c 'model_reasoning_effort="medium"' -c 'mcp_servers={}' --disable multi_agent --json -o "$dir/r<n>.md" - < "$dir/in<n>.md" > "$dir/e<n>.jsonl"
```

## Claude (when you are Codex and `claude` is on PATH)

```
python3 -c 'import uuid;print(uuid.uuid4())' > "$dir/session"
cd "$repo" && timeout 900 claude -p --model opus --effort medium --tools "Read,Grep,Glob" --strict-mcp-config --session-id "$(cat "$dir/session")" < "$dir/in1.md" > "$dir/r1.md"
```

Later rounds: the same with `-r "$(cat "$dir/session")"` in place of `--session-id …`.

## Sub-agent (otherwise)

A fresh read-only sub-agent on a strong model, with the brief as its whole prompt; in Claude Code the `Explore` type has no edit tools. Send later rounds to the same one. Where that isn't possible, start a new one with the round 1 brief, the current version and the ledger. With no sub-agent either, the review is **blocked**.
