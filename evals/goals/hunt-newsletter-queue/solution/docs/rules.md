# Who gets what, and when

## Readers

- A reader is an email address. Capitals and spaces around it make no difference: `Ann@Example.org`
  is `ann@example.org`.
- A reader gets each newsletter once.
- Who unsubscribes gets nothing from that moment on, also not what is already in the queue. Who
  subscribes again later is a reader again. The latest of the two counts.
- When three mails to an address have come back, it is blocked and gets nothing. Subscribing again
  removes the block, and the count starts anew.
- An import never brings back somebody who has unsubscribed or is blocked, and it adds nobody who is a
  reader already. Those rows are `left out`, like rows without an address.
- A reader is with us `since` the day on which they joined first, and has `received` a newsletter when it was
  sent to them. Each newsletter counts once.
- A mail that is left out for one of these reasons is `skipped`.

## Times

Our office is in Copenhagen, and every time and day that people type or see is a time there. The
zone is in the settings.

- A newsletter with `--at` goes out from that time on.
- No mail is handed over at night, from 22:00 to 7:00. What is due then waits until 7:00.
- The gateway takes a limited number of mails on one calendar day. Every mail that is handed over
  counts, also if the gateway refuses it or wants it later, or if the run is killed meanwhile. When the limit is reached the rest
  waits for the next day.

## Trying again

When the gateway wants a mail later, it is tried again after 5 minutes, then after 30 minutes and
then after 2 hours. After the fourth time it is `failed` with the reason `gave up`. A refused mail is
`failed` at once, with the reason `refused (69)`, where 69 is the exit code.

## When something goes wrong

- A mail that can't be made or handed over, for whatever reason, is `failed` with a reason. It never
  keeps the others from going out.
- Better one mail too few than the same mail twice. If a run is killed while it hands over a mail,
  nobody knows whether that one went out, so it is not tried again. The next run makes it `failed`
  with the reason `interrupted`.
- A newsletter is `finished` when nothing is waiting any more.

- One run works at a time. A run that is started while another is busy does nothing.

## The mail

It starts with `Dear Ann,`, the first word of the name. Without a name it is `Dear reader,`.
