prosecheck only reads a `.prosecheck` file in the folder I happen to be in. I want proper layered settings.

- Where a setting comes from, strongest first: command line flag, environment variable `PROSECHECK_<NAME>` (for example `PROSECHECK_MAX_LENGTH`), project file, my own file, default. A variable that is set but empty counts as not set.
- The project file is the nearest `.prosecheck` in the current folder or a folder above it. My own file is `$XDG_CONFIG_HOME/prosecheck/config`, or `~/.config/prosecheck/config` without that variable. Both have the format we have now.
- A list that starts with `+`, such as `words = + utilize, leverage`, adds to what the weaker sources say instead of replacing it. This works in files, variables and flags.
- `config list` prints every setting as `name = value (source)`, in the order of docs/settings.md. The source is `default`, `my file`, `project file` or the name of the variable. For an added-up list, name all sources it came from, weakest first, separated by `, `.
- `config set [--mine] NAME VALUE` and `config unset [--mine] NAME` change the project file, or my file with `--mine`, and create it if needed. The rest of the file, comments included, stays as it is. A value that isn't valid is refused.
- Every setting needs a flag, and yes/no settings also a `--no-` flag.

What docs/settings.md says about settings files keeps holding. Add tests and update the docs.
