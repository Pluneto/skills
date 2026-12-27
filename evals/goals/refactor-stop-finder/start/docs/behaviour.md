# Rules for the answers

**Distance.** As the crow flies on a sphere with a radius of 6,371,000 metres, rounded to
whole metres. The world is round: a stop just across the date line or on the other side
of the pole is near. Some feeds count longitude from 0 to 360, both ways of counting can
occur next to each other.

**Order.** By the rounded distance. Stops at the same rounded distance are ordered by id
as text, so `S10` comes before `S9`.

**Closed stops.** A closed stop is not in the answer. If it has `replaced_by`, passengers
still walk to the old pole, where a sign shows the way. So the replacement is in the
answer with the distance to the *closed* stop. A replacement that is closed too passes on
to its own replacement. If that ends at nothing, or goes round in circles, there is no
answer for that stop. `replaced_by` on an open stop is only a plan and has no effect.

**Once only.** A stop that is found by itself and as a replacement, or as the replacement
of several, is in the answer once, with the smallest distance.

**Mode.** `mode` is about the stop in the answer, not about the closed one it replaces.

**Platforms.** At most two stops with the same `station` are in an answer of `nearest`,
the first two in the order above. The others make room for stops further away. Stops
without a station are not limited.

**Limit.** The default is 5. `limit=0` gives all stops, still with at most two for a
station. A negative limit is a `ValueError`.

**No coordinates.** Stops for which `lat` or `lon` is `None` can't be found by
themselves. They can still be a replacement.

**Changes.** An answer always reflects every change made before it.
