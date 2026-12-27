import operator
import re
from dataclasses import dataclass
from functools import total_ordering

NUMBERS = r"\d+(?:\.\d+){0,2}"
VERSION = rf"({NUMBERS})(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
PART = re.compile(rf"(==|!=|>=|<=|>|<|~)\s*({VERSION})")


class PickError(ValueError):
    pass


def rank(word):
    return (0, int(word), "") if re.fullmatch("[0-9]+", word) else (1, 0, word)


@total_ordering
@dataclass(frozen=True)
class Version:
    major: int
    minor: int = 0
    patch: int = 0
    pre: tuple = ()

    @property
    def release(self):
        return self.major, self.minor, self.patch

    def __lt__(self, other):
        if not isinstance(other, Version):
            return NotImplemented
        return self._key() < other._key()

    def _key(self):
        return self.release, not self.pre, tuple(map(rank, self.pre))

    @classmethod
    def parse(cls, text):
        match = re.fullmatch(VERSION, text)
        if not match:
            raise PickError(f"{text!r} is not a version")
        numbers = [int(number) for number in match[1].split(".")]
        pre = tuple(str(int(w)) if re.fullmatch("[0-9]+", w) else w for w in match[2].split(".")) if match[2] else ()
        return cls(*numbers, *[0] * (3 - len(numbers)), pre)

    def __str__(self):
        return f"{self.major}.{self.minor}.{self.patch}" + (f"-{'.'.join(self.pre)}" if self.pre else "")


def below(version, top):
    return version < top and (bool(top.pre) or version.release != top.release)


SIGNS = {"==": operator.eq, "!=": operator.ne, ">=": operator.ge, "<=": operator.le, ">": operator.gt, "<": below}


@dataclass(frozen=True)
class Spec:
    text: str
    parts: tuple

    @classmethod
    def parse(cls, text):
        parts = []
        for piece in [] if text.strip() == "*" else text.split(","):
            match = PART.fullmatch(piece.strip())
            if not match:
                raise PickError(f"{text!r} is not a spec such as >=1.2,<2")
            sign, version = match[1], Version.parse(match[2])
            if sign == "~":
                numbers = match[3].count(".") + 1
                top = Version(version.major, version.minor + 1) if numbers == 3 else Version(version.major + 1)
                parts += [(">=", version), ("<", top)]
            else:
                parts.append((sign, version))
        return cls(text, tuple(parts))

    @property
    def names_test(self):
        return any(version.pre for _, version in self.parts)

    def allows(self, version):
        return all(SIGNS[sign](version, other) for sign, other in self.parts)
