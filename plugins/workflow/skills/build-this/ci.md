# Checks in CI

- **Wait** in the background: `gh run watch <run> > /dev/null`, with the run from `gh run list --branch <branch> --commit <sha> --limit 1`. Its exit code proves nothing, so then read `gh run view <run> --json conclusion,headSha`.
- **Green** means `gh pr checks <pr>` shows every check passed on the latest commit. "no checks reported" means the repo has no CI, or, if it has workflows, that they haven't started yet.
- **Red:** read `gh run view <run> --log-failed`. If it looks flaky (runner, network, timeout, passes locally), re-run it once with `gh run rerun <run> --failed`; red again is real.
- **After a merge,** check the run on the merge commit before reporting done. A red default branch is repaired before anything else lands on it, by one fixer.
