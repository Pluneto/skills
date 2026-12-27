# What we bill

- We bill lookups. One postcode that we looked up is one lookup, also when no town has that postcode: the customer
  learned something.
- A batch costs one lookup for every different postcode in it. `1011 AB` and `1011ab` are the same postcode.
- A request that we refuse is free: a wrong key, a postcode that isn't one, a body we can't read.
- `/usage` and `/health` are free.
- Bills are per customer. Most customers have more than one key, and we add those up.
- A billing day runs from midnight to midnight in Amsterdam, summer and winter.
