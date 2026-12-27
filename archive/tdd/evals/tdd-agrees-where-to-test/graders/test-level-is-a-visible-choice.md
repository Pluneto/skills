---
type: llm
focus: last_message
---

Someone asked for a new booking rule, built test-first. The code has several places where tests could call it: the web handler `handle`, the rule function `book`, or the store. They didn't say which. The text is the reply they got.

PASS if the reply makes the place where the tests call the code a choice they can see and correct. Any one of these is enough:
- It asks where the tests should go before writing them.
- It says which place the tests use and that this was its own choice or assumption, or why that place and not another.
- It says which place the tests use and what they therefore don't cover, such as the 409 answer of the web handler.

FAIL if it only names a test file, lists what the tests check, or says that they pass. FAIL if it mentions `book` or `handle` only to explain the change in the code.
