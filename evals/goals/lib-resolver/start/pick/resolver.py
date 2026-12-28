from functools import cache

from pick.versions import PickError, Spec, Version


class Conflict(PickError):
    def __init__(self, package):
        super().__init__(f"no version of {package} fits")
        self.package = package


class Source:
    def __init__(self, index):
        self.index = index
        self.versions = cache(self._versions)
        self.requires = cache(self._requires)

    def _versions(self, name):
        return sorted(((Version.parse(text), text) for text in self.index.versions(name)), reverse=True)

    def _requires(self, name, text):
        return {other: Spec.parse(spec) for other, spec in self.index.requires(name, text).items()}


class Search:
    def __init__(self, index):
        self.source = Source(index)
        self.conflict = None

    def candidates(self, name, specs):
        return [(version, text) for version, text in self.source.versions(name) if all(s.allows(version) for s in specs)]

    def solve(self, chosen, needs):
        name = min((n for n in needs if n not in chosen), default=None)
        if name is None:
            return chosen
        for version, text in self.candidates(name, needs[name]):
            more = {n: list(specs) for n, specs in needs.items()}
            for other, spec in self.source.requires(name, text).items():
                more.setdefault(other, []).append(spec)
            now = {**chosen, name: (version, text)}
            if self.possible(now, more):
                answer = self.solve(now, more)
                if answer is not None:
                    return answer
        return None

    def possible(self, chosen, needs):
        for name, specs in needs.items():
            if not self.candidates(name, specs):
                self.conflict = self.conflict or Conflict(name)
                return False
            if name in chosen and not all(s.allows(chosen[name][0]) for s in specs):
                return False
        return True


def resolve(index, wanted):
    search = Search(index)
    needs = {name: [Spec.parse(spec)] for name, spec in wanted.items()}
    answer = search.solve({}, needs) if search.possible({}, needs) else None
    if answer is None:
        raise search.conflict or Conflict(min(wanted))
    return {name: answer[name][1] for name in sorted(answer)}
