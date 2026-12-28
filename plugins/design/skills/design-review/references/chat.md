# Chat bots and notifications

- Every button tap shows a reaction within about 1 second, before the work it starts. Receive updates by webhook or long poll: a timer that polls every N seconds makes each tap wait up to N. Long work posts progress and a final result.
- Discord interactions are answered within 3 seconds or deferred, then edited or followed up.
- Every failure gets a reply: what failed, whether anything changed, what to do next.
- Length limits: Discord messages 2,000 characters, embed descriptions 4,096; Telegram messages 4,096, media captions 1,024. Split, or summarise with a link. Escape user text for that platform's Markdown.
- Rate limits: Discord per route plus a global one; Telegram about one message a second per chat and 20 a minute per group. Queue and back off so a burst drops nothing.
- Platforms redeliver. Handle each Telegram `update_id` or Discord interaction ID once.
- Role checks run on the server for every command. Personal replies go by DM or ephemeral message.
- Multi-step conversations can be cancelled, time out, and survive a restart.
- Message text is data: with an LLM behind the bot, it never picks tools or targets.
- An agent behind the chat proves its own work. List what it must read to verify each kind of action (the changed file, the service's answer, the version) and give it that access, without secrets, because every refused read becomes a check for the user.
