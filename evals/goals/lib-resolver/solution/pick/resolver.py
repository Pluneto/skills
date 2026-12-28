import re
from dataclasses import dataclass, field
from functools import cache

from pick.versions import PickError, Spec, Version

WANTED = re.compile(r"([^\[\]]+?)\s*(?:\[([^\[\]]*)\])?")


class Conflict(PickError):
    def __init__(self, package, reasons=()):
        self.package, self.reasons = package, list(reasons)
        wants = ", ".join(f"{who} {'want' if who == 'you' else 'wants'} {spec}" for who, spec in self.reasons)
        super().__init__(f"no version of {package} fits" + (f": {wants}" if wants else ""))


def read_needs(needs):
    found = []
    for text, spec in needs.items():
        match = WANTED.fullmatch(text.strip())
        if not match:
            raise PickError(f"{text!r} is not a package such as maps or maps[web]")
        extras = frozenset(extra.strip() for extra in (match[2] or "").split(",") if extra.strip())
        found.append((match[1], extras, Spec.parse(spec)))
    return found


class Source:
    def __init__(self, index):
        self.index = index
        self.versions = cache(self._versions)
        self.requires = cache(self._requires)
        self.withdrawn = cache(self._withdrawn)
        self.extras = cache(self._extras)

    def _versions(self, name):
        return sorted(((Version.parse(text), text) for text in self.index.versions(name)), reverse=True)

    def _requires(self, name, text):
        return read_needs(self.index.requires(name, text))

    def _withdrawn(self, name):
        ask = getattr(self.index, "withdrawn", None)
        return {Version.parse(text) for text in ask(name)} if ask else set()

    def _extras(self, name, text):
        ask = getattr(self.index, "extras", None)
        return {extra: read_needs(needs) for extra, needs in ask(name, text).items()} if ask else {}


@dataclass
class Asked:
    specs: dict = field(default_factory=dict)
    extras: dict = field(default_factory=dict)

    def copy(self):
        return Asked({name: list(specs) for name, specs in self.specs.items()}, dict(self.extras))

    def add(self, who, needs):
        for name, extras, spec in needs:
            known = self.specs.setdefault(name, [])
            if (who, spec) not in known:
                known.append((who, spec))
            self.extras[name] = self.extras.get(name, frozenset()) | extras


class Search:
    def __init__(self, index, locked, pre):
        self.source, self.locked, self.pre = Source(index), locked, pre
        self.conflict = self.second = None

    def fits(self, name, version, text, asked):
        return (all(spec.allows(version) for _, spec in asked.specs[name])
                and (not asked.extras[name] or asked.extras[name] <= set(self.source.extras(name, text))))

    def allowed(self, name, version, asked):
        if self.locked.get(name) == version:
            return True
        specs = [spec for _, spec in asked.specs[name]]
        if version.pre and name not in self.pre and not any(spec.names_test for spec in specs):
            return False
        return version not in self.source.withdrawn(name) or any(("==", version) in spec.parts for spec in specs)

    def candidates(self, name, asked):
        found = [(version, text) for version, text in self.source.versions(name) if self.fits(name, version, text, asked)]
        return sorted(found, key=lambda pair: (self.locked.get(name) != pair[0], not self.allowed(name, pair[0], asked)))

    def fail(self, name, chosen, asked):
        conflict = name, dict(chosen), asked.copy()
        self.second = self.second or conflict
        if not any(self.allowed(name, version, asked) for version, _ in self.candidates(name, asked)):
            self.conflict = self.conflict or conflict

    def explain(self):
        package, chosen, asked = self.conflict or self.second
        skipped = {package}
        while True:
            name = min((n for n in asked.specs if n not in chosen and n not in skipped), default=None)
            if name is None:
                return Conflict(package, [(who, spec.text) for who, spec in asked.specs[package]])
            found = self.candidates(name, asked)
            if found:
                chosen[name] = found[0]
                asked.add(f"{name} {found[0][1]}", self.source.requires(name, found[0][1]))
                self.with_extras(chosen, asked)
            else:
                skipped.add(name)

    def with_extras(self, chosen, asked):
        done = set()
        while True:
            waiting = [(name, extra) for name, extras in asked.extras.items() if name in chosen for extra in sorted(extras)
                       if (name, extra) not in done]
            if not waiting:
                return True
            for name, extra in waiting:
                text = chosen[name][1]
                if extra not in self.source.extras(name, text):
                    self.fail(name, chosen, asked)
                    return False
                asked.add(f"{name} {text}", self.source.extras(name, text)[extra])
                done.add((name, extra))

    def solve(self, chosen, asked):
        name = min((n for n in asked.specs if n not in chosen), default=None)
        if name is None:
            return chosen if self.finished(chosen, asked) else None
        for version, text in self.candidates(name, asked):
            now, more = {**chosen, name: (version, text)}, asked.copy()
            more.add(f"{name} {text}", self.source.requires(name, text))
            if self.with_extras(now, more) and self.possible(now, more):
                answer = self.solve(now, more)
                if answer is not None:
                    return answer
        return None

    def finished(self, chosen, asked):
        for name, (version, _) in chosen.items():
            if not self.allowed(name, version, asked):
                self.fail(name, chosen, asked)
                return False
        return True

    def possible(self, chosen, asked):
        for name in asked.specs:
            if not self.candidates(name, asked):
                self.fail(name, chosen, asked)
                return False
            if name in chosen and not self.fits(name, *chosen[name], asked):
                self.fail(name, chosen, asked)
                return False
        return True


def resolve(index, wanted, *, locked=None, update=(), pre=()):
    update = set(update)
    kept = {name: Version.parse(text) for name, text in (locked or {}).items() if name not in update}
    search, asked = Search(index, kept, set(pre)), Asked()
    asked.add("you", read_needs(wanted))
    answer = search.solve({}, asked) if search.possible({}, asked) else None
    if answer is None:
        raise search.explain()
    return {name: answer[name][1] for name in sorted(answer)}
