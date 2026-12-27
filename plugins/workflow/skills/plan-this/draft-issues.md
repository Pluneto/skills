# Planning draft issues

`issues <n…>` makes those GitHub issues the goal. Labels and commands come from `docs/agents/issue-tracker.md`; without it the labels are `draft` and `planned`.

- Read each issue with its comments. One without the draft label is not a draft: say so, and plan it only if the user insists.
- Drafts that share a goal get one plan, with the lowest number as parent; unrelated groups are planned one after another. Show the grouping along with the rewritten goal. Where a group's drafts differ in priority or milestone, ask which the parent takes (recommend the highest priority and the parent's own milestone).
- After the plain yes (unattended, being given these issues is enough), per group: save the plan file, post it on the parent (`gh issue comment <parent> --body-file <plan file>`), set the chosen priority label and milestone, and swap the draft label for the planned label. Make each other draft a sub-issue of the parent, remove its draft label and close it with the comment `planned in #<parent>`. Name `/build-this <parent>` as the next step.
