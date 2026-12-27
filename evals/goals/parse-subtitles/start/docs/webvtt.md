# WebVTT

What we agreed with the people who run the web player. subs can't do any of this yet.

## The file

- The first line is `WEBVTT`, alone or followed by a space or tab and any text. More header lines may follow, up to the first empty line.
- After that come blocks with empty lines between them. A block that starts with the word `NOTE` is a comment. `STYLE` and `REGION` blocks hold settings for the player and must come before the first subtitle. All other blocks are subtitles.
- A subtitle may have a name on the line above its times. It can be any text, also a number.
- Times have a point: `00:01:02.500`. The hours may be missing: `01:02.500`. We always write them.
- Settings may follow the end time, after a space: `00:01.000 --> 00:02.000 line:0 align:start`.

## The text

- `&`, `<` and `>` are written `&amp;`, `&lt;` and `&gt;`. `&nbsp;` is the space that doesn't break, U+00A0. Any other `&` is just text.
- `<b>`, `<i>` and `<u>` are formatting as in `.srt`, but can have classes: `<b.loud>`.
- There are more tags, such as `<v Ann>` for the speaker and `<c.yellow>`. `.srt` has nothing like them.
- `<00:01:03.000>` in the middle of a text says when the next words appear. It is a time in the film like the others, so it moves with its subtitle.

## From one to the other

- To `.srt`: `<b>`, `<i>` and `<u>` stay, without classes. Other tags go and the words inside them stay. `&amp;` and its friends become the character. Header, notes, styles, names and settings are dropped.
- To `.vtt`: `<b>`, `<i>` and `<u>` stay, other tags go, and every other `&`, `<` and `>` is written the WebVTT way. The numbers are not kept as names.
- When parts are joined, the first part's header is used if it has one, and the `STYLE` and `REGION` blocks of all parts come before the first subtitle.

[format.md](format.md) holds for WebVTT as well, apart from numbers and the comma.
