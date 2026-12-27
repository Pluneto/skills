# What visitors can count on

- Values of fields marked `private` never leave our server. They aren't sent to hooks.
- A visitor can ask us to erase a submission. From that moment its values are nowhere in our database any more, and we
  don't send them to anybody.
- Secrets of hooks and values of visitors never appear in an answer of the API, except for the values in
  `GET /submissions/{id}`.
