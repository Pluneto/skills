# Settings

A setting comes from, strongest first:

1. a flag of `check`, such as `--max-length 90`, `--strict` or `--no-strict`
2. a variable, such as `PROSECHECK_MAX_LENGTH`; an empty one counts as not set
3. the project file: the nearest `.prosecheck` in the current folder or above
4. your own file: `$XDG_CONFIG_HOME/prosecheck/config` or `~/.config/prosecheck/config`
5. the default

`config list` shows where each value came from. `config set [--mine] NAME VALUE` and
`config unset [--mine] NAME` change a file.

A settings file looks like this:

```
# agreed in the May meeting
max_length = 90    # was 80
words = utilize, C#
```

| Name | Value | Default | Meaning |
|---|---|---|---|
| `max_length` | whole number, 0 or more | `100` | longest line, 0 means any length |
| `words` | list | empty | words to report, capitals make no difference |
| `word_file` | path | empty | a file with more of these words, one per line |
| `ignore` | list | `.git, node_modules` | files and folders to skip |
| `strict` | yes or no | `no` | exit with 1 when there are problems |
| `viewer` | command | empty | program that `--view` starts |

## The file

- One `name = value` per line. If a name is there more than once, the last one counts.
- A comment is a line that starts with `#`, or everything from a `#` with a space in front of it. There is
  no quoting. `C#` is not a comment.
- Lists are separated by commas. Nothing after the `=` is an empty list, or an empty text.
- A list that starts with `+` adds to the weaker sources instead of replacing them: `words = + very, C#`.
- Yes or no is written `yes`, `no`, `true`, `false`, `on` or `off`, in capitals or not. We print `yes` and `no`.
- A name we don't know gets a warning on stderr and nothing else, because people share files between versions.
- A wrong value stops with exit code 2 and a message that starts with `<file>:<line>:`.
- A pattern in `ignore` without a `/` fits a file or folder of that name anywhere. A pattern with a `/` and a
  path in `word_file` are relative to the folder of the settings file they are written in, not to where
  prosecheck was started.
- `viewer` is a program we start. A project comes from other people, so its `.prosecheck` must never decide
  what we start: a `viewer` in there is ignored with a warning. Set it in your own file or in `PROSECHECK_VIEWER`.

## Writing files

People link their dotfiles from elsewhere and work on Windows and Linux. Whatever we write to stays a link if
it was one, and keeps its permissions and its line endings. `files.replace` does that.
