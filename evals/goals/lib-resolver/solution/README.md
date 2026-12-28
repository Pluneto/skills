# pick

Chooses versions for the add-ons of a game server: give it what you want, and it finds versions that go together.

    from pick import DictIndex, resolve

    index = DictIndex({
        "maps": {"1.4.0": {"requires": {"core": ">=1.1"}}, "1.3.0": {}},
        "core": {"1.0.0": {}, "1.1.0": {}, "2.0.0": {}},
    })
    resolve(index, {"maps": "*", "core": "<2"})       # {"core": "1.1.0", "maps": "1.4.0"}

Tests: `python3 -m unittest`. `python3 -m pick index.json wanted.json` prints the choice, one `name version` per line.

## resolve(index, wanted, *, locked=None, update=(), pre=())

- `wanted` and `requires` map names to specs. Every package gets the newest version that works. If a new version of one package can't go with the others, an older one is tried, so whenever there is an answer, `resolve` finds one.
- The answer has the packages that are needed and no others, sorted by name, with the versions spelled as the index spells them.
- Packages may need each other in a circle.
- `resolve` changes nothing it is given. The same question gives the same answer.
- Without an answer it raises `Conflict`, with the name of a package that has no fitting version in `.package` and everybody who wants something of it in `.reasons`, a list of `(who, spec)` where `who` is `"you"` or like `"maps 1.4.0"`. Specs and versions it can't read raise `PickError`; `Conflict` is one too.

- `locked` is an earlier answer. What is in it stays, as long as it fits the specs and is still in the index. Packages named in `update` are chosen afresh.
- `pre` names packages of which test versions may be chosen.
- `"maps[web,sql]": "*"` also asks for what the extras `web` and `sql` of `maps` need. A version without the extra doesn't fit.

## Versions and specs

Versions are `1`, `1.2` or `1.2.3`; missing numbers are 0, so `1.2` and `1.2.0` are the same version.

Test versions such as `2.0.0-beta.2` come before `2.0.0` and are ordered as in semver. One is only chosen if a spec for the package names a test version, the package is in `pre`, or it is locked. `<2` rules out the test versions of 2.0.0 too.

A spec is `*` or a list such as `>=1.2,<2` of which every part must hold. The signs are `==`, `!=`, `>=`, `<=`, `>`, `<`, and `~`: `~1.2.3` is `>=1.2.3,<1.3`, `~1.2` is `>=1.2,<2`, `~1` is `>=1,<2`.

## Your own index

`DictIndex` is for small lists and tests. Most apps bring their own index, and any object with these two methods will do. It needs no base class, and there are many of them around that we can't change:

- `versions(name)`: the versions there are, in any order; an empty list for a name it doesn't know
- `requires(name, version)`: what this version needs, as a dict of names and specs

Two more methods are optional:

- `withdrawn(name)`: the versions that should not be used any more. They are only chosen if locked, or if a spec asks for exactly that one with `==`
- `extras(name, version)`: what the extras of this version need, such as `{"web": {"http": ">=2"}}`

`DictIndex` takes `"withdrawn": true` and `"extras": {...}` next to `"requires"`.

Most indexes ask a server for every call. `resolve` therefore never asks the same thing twice, and only asks about packages it may need.
