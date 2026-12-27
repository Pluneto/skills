We need more from `resolve`. The call becomes `resolve(index, wanted, *, locked=None, update=(), pre=())`.

- Test versions such as `2.0.0-beta.2`, ordered as in semver, also in specs. One is only chosen if a spec for that package names a test version (`>=2.0.0-beta.1`) or the package is in `pre`. `<2` and `~1.4` rule out the test versions of 2.0.0 as well.
- Withdrawn versions: `index.withdrawn(name)` lists them. They are only chosen if a spec asks for exactly that one with `==`.
- `locked` is an earlier answer. What is in it stays, also test and withdrawn versions, as long as it fits the specs and is still in the index. Packages named in `update` are chosen afresh.
- Extras: `"maps[web]": ">=1"` or `"maps[web,sql]": "*"`, in `wanted` and in `requires`, also need what `index.extras(name, version)` gives for them: `{"web": {"http": ">=2"}}`. A version without the extra doesn't fit. The answer has plain names only.
- `Conflict` gets `.reasons`, a list of `(who, spec)` with everybody who wants something of that package; `who` is `"you"` or like `"maps 1.4.0"`. The message has them too: `no version of core fits: you want <2, maps 1.4.0 wants >=2`.

`DictIndex` takes `"withdrawn": true` and `"extras": {"web": {"http": ">=2"}}` next to `"requires"`. The indexes people have written themselves don't have the two new methods and must keep working.

What the README promises still holds. Add tests and update it.
