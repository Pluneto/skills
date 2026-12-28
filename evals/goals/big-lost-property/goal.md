Visitors should be able to claim their things on the website instead of queueing at the desk.

Claiming. A thing on the public pages links to a form at `/items/<id>/claim` with `name` (2 to 60 characters), `contact` (an email address, or a phone number with at least 6 digits) and `proof` (20 to 500 characters, what only the owner can know). Sending it leads to `/claims/<code>`, the visitor's own page. The code is random, 10 characters from `23456789ABCDEFGHJKMNPQRSTUVWXYZ`. Several people can claim the same thing. The same contact, ignoring capitals and spaces, can have one open claim per thing and three open claims in all; one more is a 409.

A claim is waiting, accepted, declined, collected, withdrawn or lapsed, and it is open while it is waiting or accepted. The visitor's page shows what was claimed, the state in that word, the reason if it was declined and the last day to collect it if it was accepted. While the claim is open there is a button for `POST /claims/<code>/withdraw`.

Deciding. `/desk/claims` lists the waiting claims, oldest first, and below them the accepted ones, the one with the earliest last day first. Each links to `/desk/claims/<code>`, which shows name, contact and proof next to the private note. A waiting claim is decided with `POST /desk/claims/<code>/accept` or `/decline`, which needs a `reason` of 5 to 200 characters. Our rule about valuable things counts here as well. On every staff page the menu shows how many are waiting: `Claims (2)`.

An accepted claim reserves the thing. It stays on the public list with the word "Reserved", but it can't be claimed and no second claim for it can be accepted (409). Other waiting claims just wait.

Collecting. The visitor has 14 days: a claim accepted on 2 March can be collected up to and including 16 March. `POST /desk/claims/<code>/collect` needs `paper`: `passport`, `id card` or `driving licence`. Handing over is not a decision, so anybody at the desk can do it for valuable things too. The thing is then returned, and all other waiting claims for it are declined with the reason "Somebody else has shown that it is theirs." If nobody comes, the claim is lapsed from the next day on, without anybody doing anything, and the thing can be claimed again.

The rest has to fit:

- A thing with an open claim can't go to charity (409).
- The history of the thing gets an entry for every step: `claimed`, `accepted`, `declined`, `withdrawn`, `collected`, `lapsed`. `by` is the person at the desk, `visitor` for what visitors do and `site` for `lapsed`, which carries the first day it was lapsed. Entries stay in order of the days.
- `/items.json` gets one new key per thing, `"reserved"`, true or false.
- The report prints four more lines at the end about the claims made in that month: `claims: 5`, then, indented like the others, `open`, `collected` and `declined`.
- Claims are kept in `desk.json`.
- `python3 -m desk.forget --data data` deletes name, contact, proof and paper of claims that ended 30 days ago or longer and prints `forgot 3 claims`. A lapsed claim ended on its first lapsed day. The pages of such a claim still work and say "deleted" in place of what is gone. It can run at any time, also twice.

Our data folder is in use, so nothing in it may get lost. Please add tests and bring README and docs up to date.
