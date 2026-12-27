---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Skill, Bash, Edit, Write]
---

Add `late_fee(days)` to fees.py, test-first, with the tests in test_fees.py. The first 2 days late are free. After that it costs 0.50 per day, counted from day 3, so 4 days late is 1.00. The fee never goes above 10.00.
