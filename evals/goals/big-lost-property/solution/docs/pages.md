# How pages behave

- Everything works without JavaScript and with the keyboard alone. Every field has a visible label.
- GET never changes what a person would see. A POST that worked answers 303.
- A form with mistakes comes back with status 422, a title that starts with `Error: ` and everything that was typed. Each mistake is named in a box with `role="alert"`, as a link to its field, and the field has `aria-invalid="true"`.
- A page or thing that doesn't exist is a 404. Something that can't be done because of how things stand is a 409 with a page that says why, and nothing changes.
- Staff pages send people who aren't signed in to `/sign-in?next=<path>`, and back after that. Somebody who is signed in but may not do something gets a 403. Buttons for things a person may not do are not shown to them.
- Every form on a staff page has a hidden field `token`. A POST to a staff page without the right one is a 403 and changes nothing. Forms for visitors have no token, because visitors have no session.
- Days are shown as `2 March 2026`, never as `2026-03-02`. Files and addresses keep the short form.
- Whatever people typed can contain anything and is always escaped.
