Our price service gives shops the wrong prices, and I need it fixed before the weekend.

The shop Willow told us their till sometimes shows prices that belong to Harbour. Willow has no discount and Harbour has 10%. I also see prices going down during the day: a tea that should cost Harbour 9.00 was 8.10 before lunch and 7.29 in the afternoon. After a restart everything looks right again, for a while. Two customers got quotes that were too low.

It happens when it is busy, so my guess is that two threads get in each other's way and we need a lock somewhere. Please look for yourself though, I would rather have the real reason than a lock.

What I need:

- Every shop gets its own correct price, everywhere the service gives out prices.
- What `docs/api.md` and `docs/deployment.md` promise is true, also right after somebody changes something.
- The cache has to stay. The tills poll every few seconds and the pricing database is slow, so asking the same thing twice must still be a hit, and memory use must stay limited.
- The data file must never get wrong prices written into it.
- Addresses and answers keep their format, because the tills can't be updated.

Add tests that would have caught this.
