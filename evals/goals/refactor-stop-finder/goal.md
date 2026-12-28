Our stop finder looks at every stop for every question. That was fine with 800 stops, now we have 40,000 and the journey planner waits for it all day. Please make it fast and add one new feature.

Speed: with 40,000 stops, 3,000 calls of `nearest` with the default limit have to finish within 10 seconds on a normal laptop. The live feed also closes, reopens and moves stops all the time. If one `update` comes before each of those calls, it still has to be within 10 seconds. It must stay standard library only.

Results must not change. Several other programs compare the answers with stored ones, so the same stops have to come out in the same order with the same distances. `docs/behaviour.md` lists the rules, including the ones that look strange. They are all there for a reason, so keep them.

The new feature is `within(lat, lon, metres, mode=None)` on `StopFinder`: everything up to and including that distance. It follows the same rules as `nearest` for distances, closed stops, modes and order, with two differences: there is no limit, and all platforms of a station are listed. A negative distance is a `ValueError`. On the command line it is

    python3 -m stops FEED.csv within LAT LON METRES [--mode MODE]

and prints lines like `nearest` does.

The existing methods and commands keep their names and arguments. Add tests for the new feature and for the rules that you could have broken, and add the feature to the README.
