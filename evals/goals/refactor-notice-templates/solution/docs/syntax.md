# Templates

A tag stands between `{{` and `}}`, on one line. `{{` without `}}` on the same line is
ordinary text. `\{{` gives `{{` and what follows is not a tag.

## Fields

- `{{name}}` is replaced by the value. Spaces at both ends of the value are removed.
- Capitals, spaces and underscores in names make no difference: `{{Flat No}}` finds the
  column `flat_no`. If several columns fit, the first one counts.
- `{{name|neighbour}}` gives `neighbour` if there is no such field or it is empty.
- A field that does not exist and has no such fallback stays in the text exactly as it was
  typed, so that it catches the eye, and is reported as missing.
- A value is put in as it is. Tags and backslashes in it have no meaning.
- A value with several lines keeps its shape: the second and later lines are moved to the
  right with spaces, to the column in which the first one starts on the finished page. The
  line ends are those of the first line of the template.

## Lines

- If a line has at least one field and only spaces are left after filling in, the line is
  removed. This is for the second line of an address. An empty line without fields stays.
- A tag for a condition that stands alone on its line, spaces aside, takes the whole line
  with it. If there is something else on the line, only the tag disappears.
- What a line is, is decided after the conditions: only fields in the part that is used
  count, and a line can be put together from several parts.

## Conditions

    {{#if balance}}
    You owe {{balance}}.
    {{else}}
    Nothing to pay.
    {{/if}}

- No is: a field that does not exist, an empty one, and `0`, `no` and `false` in any
  capitals. Everything else is yes.
- `{{#if status = paid}}` compares the value, ignoring capitals.
- Conditions can stand inside each other. `{{else}}` is optional.
- A field in a condition is never reported as missing.

## Lists

    {{#each repairs}}
    - {{date}}: {{what|no description}}
    {{else}}
    Nothing is open.
    {{/each}}

- The field holds a list of records. Inside, a name is looked up in the item first, then
  in what is around it.
- `{{number}}` counts the items from 1, unless the item has a field with that name.
- `{{else}}` is optional. It is used when the list is empty or there is no such field.
- Lists and conditions can stand inside each other. An empty list is a no in `{{#if}}`.
- The rules for lines and fields hold inside as well.

## Mistakes

A mistake is reported for every record, also when it is in a part that is not used:

    line 3: {{#if}} is never closed
    line 7: {{/if}} without {{#if}}
    line 7: {{else}} without {{#if}}
    line 7: second {{else}}
    line 2: unknown tag {{#loop x}}

Mistakes with `{{#each}}` and `{{/each}}` are reported in the same way. The first mistake from the top counts. A condition that is never closed is only noticed
at the end, and then the last one that was opened is named.
