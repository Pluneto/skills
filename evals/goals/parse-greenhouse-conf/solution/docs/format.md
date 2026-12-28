# Settings files

    # Greenhouse 2, planted in March
    name = "Tomatoes # 2"

    [north]
    temp_min = 12        # frost in May!
    temp_max = 28
    water    = 06:00, 12:00,
               18:00
    label_color = "#a0c040"

- `[north]` starts a section. The key of a setting in it is `north.temp_min`. A section name can have dots itself: `temp_min` under `[east.shelf]` is `east.shelf.temp_min`. Settings before the first section have a key without a dot.
- A section may appear several times. If a setting appears several times, the last one counts.
- `include shared/north.conf` reads another file at this point, seen from the folder of this one. That file starts outside any section, and afterwards the section from before goes on. Files can't include themselves, also not through others.
- Names start at the beginning of the line and are letters, digits, `_` and `-`. Capitals make no difference: `Temp_Min` is `temp_min`.
- Spaces around the value don't belong to it. A line that starts with a space or tab goes on with the value of the line above, with one space in between.
- A line whose first character other than spaces is `#` or `;` is a comment. After a value, a comment starts with `#` that has a space or tab in front of it, so `a#b` is a value.
- A value in double quotes can hold anything. In it, `\"`, `\\` and `\n` stand for a quote, a backslash and a new line.
- The first controllers wrote `Temp_Min: 12`. A colon means the same as `=`; whichever comes first counts.
