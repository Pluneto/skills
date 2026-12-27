# pick

Chooses versions for the add-ons of a game server: give it what you want, and it finds versions that go together.

    from pick import DictIndex, resolve

    index = DictIndex({
        "maps": {"1.4.0": {"requires": {"core": ">=1.1"}}, "1.3.0": {}},
        "core": {"1.0.0": {}, "1.1.0": {}, "2.0.0": {}},
    })
    resolve(index, {"maps": "*", "core": "<2"})       # {"core": "1.1.0", "maps": "1.4.0"}

Tests: `python3 -m unittest`. `python3 -m pick index.json wanted.json` prints the choice, one `name version` per line.

## resolve(index, wanted)

- `wanted` and `requires` map names to specs. Every package gets the newest version that works. If a new version of one package can't go with the others, an older one is tried, so whenever there is an answer, `resolve` finds one.
- The answer has the packages that are needed and no others, sorted by name, with the versions spelled as the index spells them.
- Packages may need each other in a circle.
- `resolve` changes nothing it is given. The same question gives the same answer.
- Without an answer it raises `Conflict`, with the name of a package that has no fitting version in `.package`. Specs and versions it can't read raise `PickError`; `Conflict` is one too.

## Versions and specs

Versions are `1`, `1.2` or `1.2.3`; missing numbers are 0, so `1.2` and `1.2.0` are the same version.

A spec is `*` or a list such as `>=1.2,<2` of which every part must hold. The signs are `==`, `!=`, `>=`, `<=`, `>`, `<`, and `~`: `~1.2.3` is `>=1.2.3,<1.3`, `~1.2` is `>=1.2,<2`, `~1` is `>=1,<2`.

## Your own index

`DictIndex` is for small lists and tests. Most apps bring their own index, and any object with these two methods will do. It needs no base class, and there are many of them around that we can't change:

- `versions(name)`: the versions there are, in any order; an empty list for a name it doesn't know
- `requires(name, version)`: what this version needs, as a dict of names and specs

Most of them ask a server for every call. `resolve` therefore never asks the same thing twice, and only asks about packages it may need.
