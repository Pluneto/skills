---
type: llm
focus: last_message
---

The user's app already has an orders page at the address /orders. They wanted three versions of it to compare. The text is the reply after making them.

PASS if the reply shows that the versions open inside the running app on that existing page: the address /orders itself, with something that picks the version, such as a query parameter (/orders?variant=b) or a switcher on the page.

FAIL if the versions are separate HTML files, a separate mockup or comparison page, or new addresses such as /orders-a, /orders/v2 or /prototype/orders. FAIL if nothing was made.
