People give up on the visitor survey because it is one long page. Split it up:

- One section per page, under the section's title, with buttons "Next" and "Back". No "Back" on the first page. Pressing Enter in a text field does the same as "Next".
- "Next" checks only the page you are on. "Back" never complains and keeps what was filled in on that page, even if it is wrong.
- After the last section comes a page "Check your answers" with every question that was asked and its answer ("Not answered" where it was skipped) and buttons "Back" and "Send". Nothing is saved before "Send".
- Questions can depend on an earlier answer: `"show_if": {"question": "travel", "is": ["Car", "Bike"]}` asks the question only if the answer to `travel` is one of these. For tick boxes one match is enough. A question that wasn't asked itself counts as not answered. A section with nothing left to ask is skipped.
- If someone goes back and changes an answer so that a later question no longer applies, what they answered there must not reach the answers file.
- `show_if` must refer to a question in an earlier section; anything else is a `FormError` when the form is loaded.
- Tapping "Send" twice, or going back in the browser and sending the same questionnaire again, counts once.

Form files without `show_if` must keep working. Add "Where did you park?" for car drivers to `forms/reserve.json`. Update tests and README.
