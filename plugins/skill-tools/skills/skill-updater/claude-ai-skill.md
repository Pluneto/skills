# Deliver a claude.ai skill

1. Copy the skill folder to a scratch location under the same folder name, and edit the copy.
2. From skill-creator's folder run `python3 -m scripts.package_skill <path/to/skill-folder> <output-dir>`; it also validates the frontmatter. Without it, from the parent folder: `python3 -m zipfile -c <name>.skill <name>/`, after deleting `evals/` and `__pycache__/` from the copy.
3. The file is named `<original-name>.skill`, or the upload adds a second skill instead of replacing the first. `python3 -m zipfile -l <name>.skill` shows `<name>/SKILL.md` at the top level.
4. Send the file itself with the file-delivery tool, not the SKILL.md text. One file per skill.
5. Tell the user it isn't live until they upload it in claude.ai under Customize → Skills, replacing the existing version.
