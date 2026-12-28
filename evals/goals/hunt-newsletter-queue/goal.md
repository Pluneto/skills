Since we have more readers, the complaints about our newsletter program pile up:

1. Mrs Olsen unsubscribed twice. The website says she is out, and she still gets every issue.
2. Some readers get an issue twice. A few are in the list twice, but Bo Madsen is in it only once and got two as well.
3. An issue that I plan for 9 in the morning arrives at 10, and in summer at 11.
4. `status` said `finished` for the last issue, but about forty readers never got it. There was no error. Mostly people who have been with us for years.
5. The company behind the gateway says that we go over the 500 mails a day now and then. Their numbers are often higher than what our `day` shows.
6. Somebody unsubscribed in the evening while an issue was in the queue, and got it the next morning.

My guess for 2 is that the gateway sends them double, and for 4 that the timer stops the program. Please find the real causes and fix them wherever they do harm, not only in these six cases. `docs/rules.md` and `docs/data.md` say how it should be, also where the program does something else.

A run can take an hour, and it can be killed at any moment. While it is busy all other commands have to work as usual. Who unsubscribes during a run gets nothing if their mail has not gone out yet, and `status` and `day` show how far the run is.

Our database has to work as it is, without a repair command:

- Readers who are in the list more than once, with different capitals or spaces, are one reader. Leave the rows, the website counts them.
- If such a reader is in the queue twice for one issue, one mail goes out and the other is `skipped`.
- For issues that are planned already, the time is stored as I typed it, as if it were UTC. They have to go out at the time I typed.
- Where mails are still waiting although the issue is marked as finished, the next run sends them.

I need two new commands. `python3 -m mailer DB retry ID` puts the failed mails of an issue back into the queue, with all their tries. Those that were `interrupted` stay as they are, because they may have arrived. So do mails to readers who are unsubscribed or blocked by now, or who got the issue in the meantime with another spelling. It prints `queued 3 of 5`: 5 had failed. My script needs the exit code: 1 when nothing was queued, 3 when there is no such issue.

`python3 -m mailer DB report ID` prints one JSON object, for the program of our advertisers:

- `issue`: `"N-0007"` for number 7
- `planned`: the time as `"05.11.2026 09:00"`, or `""` for an issue without one
- `first` and `last`: when the first and the last mail was handed over, as `"2026-11-05T09:00:00+01:00"` in our time, or null
- `readers`: how many different readers it was for
- `delivered`: the percentage of them who got it, a number with one decimal such as `97.5`
- `days`: how many mails were handed over on each day, `{"2026-11-05": 500, "2026-11-06": 12}`
- `skipped`: why mails were left out, always with these three: `{"unsubscribed": 2, "blocked": 0, "twice": 1}`
- `failed`: a list of `{"email": "ann@example.org", "reason": "gave up"}`, sorted by address, in small letters and without spaces
- `complete`: `"yes"` when nothing is waiting any more, else `"no"`

All other commands keep their arguments and their output. Please add tests for what you find, and bring the docs up to date.
