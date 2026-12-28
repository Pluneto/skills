We run a wall of parcel lockers with this service, and these are the complaints since the summer:

1. A customer could not open her door with the code from the message. I searched for the same code in the office and found her parcel at once.
2. A man typed in his code and the door with somebody else's parcel opened.
3. A few people got a reminder although they had already collected. One got the same reminder twice.
4. One morning locker 7 was shown as free with a parcel in it. That parcel is not in the list at all, although the customer has the message for it.
5. People who come in the evening after work say they paid for a day too many, some parcels expired a day early, and the monthly report does not match the money we got.

I suspect the keypad for the first two and a restart for the fourth, but please find out. Fix the causes, also where nobody has complained yet. The `docs` folder is what we promised. Where the program does something else, the docs are right. Files from older versions must work as they are.

Codes:

- A code always has six digits, in every answer and message. Where an old file has a shorter number, the zeros in front are missing.
- A new code is never one that another waiting parcel has. Such a number is skipped. The code of a parcel that is no longer waiting may be used again, and then opens the new parcel.
- Our file may already hold two waiting parcels with the same code. The door then opens neither of them and answers 409 `code not unique`.
- For these the office needs `POST /parcels/12/code`. It gives the parcel a new code and answers 200 with `{"id": 12, "code": "004512"}`. The old code stops working at once. The customer gets a message of the kind `code` with the text `New code for locker 7: 004512`.

The nightly job:

- While it runs, the door has to answer within 2 seconds, also when the gateway needs much longer for one message.
- Nothing that happens during the job gets lost, and whoever collects before their turn gets no reminder.
- If the job is killed halfway and started again, or runs twice at the same time by accident, nobody gets the same reminder twice.

And one new thing. People on holiday want to keep their parcel longer, with `POST /parcels/12/extend` and `{"days": 3}`:

- `days` is a whole number from 1 to 7, otherwise 400 `bad days`.
- The last day moves that many days later. The answer is 200 with `{"id": 12, "last_day": "2026-11-13"}`.
- It works once for each parcel, after that 409 `already extended`.
- The costs go on as usual, and so does the limit of 4.00.
- The final reminder goes out on the day before the new last day, even if the one for the old last day has already gone out.
- Every parcel in an answer also has `last_day` and `extended` (true or false).
- The report gets a last column `extended` with `yes` or `no`. In the total line it is empty.

`code` and `extend` are only for waiting parcels, otherwise 409 `not waiting`. An unknown number gives 404 `no such parcel`.

Please add tests and bring the docs up to date.
