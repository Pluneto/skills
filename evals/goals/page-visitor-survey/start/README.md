# visitor survey

A questionnaire for visitors of a nature reserve, filled in on tablets in the visitor centre and on people's own phones.

    python3 -m survey forms/reserve.json --answers answers.csv --port 8000
    python3 -m survey.report forms/reserve.json answers.csv
    python3 -m unittest

`survey.app.make_app(form_path, answers_path)` returns the WSGI application. `/` shows the questionnaire, `/thanks` is shown afterwards.

## The form file

A form has a `title` and `sections`; a section has a `title` and `questions`. Each question has a unique `id`, a `text` and a `kind`:

| Kind | Field | Stored as |
|---|---|---|
| `text` | one line | the text |
| `long` | several lines | the text |
| `number` | a whole number from `min` to `max` | the number |
| `one` | radio buttons for the `options` | the option |
| `many` | tick boxes for the `options` | the options in the order of the form, joined with `; ` |

`"required": true` means it can't be skipped.

## How pages behave

- Everything works without JavaScript and with the keyboard alone. The tablets refuse cookies.
- Every field has a visible label. Radio buttons and tick boxes sit in a `fieldset` whose `legend` is the question.
- When an answer is missing or wrong, the page comes back with status 422 and everything the person gave is still there. A box with `role="alert"` at the top links to each question that needs attention.
- After sending, the browser is redirected with 303, so that reloading does not send twice.
- A tablet is used by one visitor after another. Pages are sent with `Cache-Control: no-store`, and no answer ever appears in an address, because the next visitor can see the history.

## The answers file

One line per finished questionnaire: `sent` (UTC) and one column per question, in the order of the form. Only finished questionnaires are in it.

When the form gets a new question, the file already has lines without it. The new column is added at the end and older lines stay as they are, with nothing in the new column. Columns of questions that are gone stay. `survey.answers.append` does this, and the report reads all of it.
