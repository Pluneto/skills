import operator
import re
from dataclasses import dataclass

NUMBERS = r"\d+(?:\.\d+){0,2}"
PART = re.compile(rf"(==|!=|>=|<=|>|<|~)\s*({NUMBERS})")
SIGNS = {"==": operator.eq, "!=": operator.ne, ">=": operator.ge, "<=": operator.le, ">": operator.gt, "<": operator.lt}


class PickError(ValueError):
    pass


@dataclass(frozen=True, order=True)
class Version:
    major: int
    minor: int = 0
    patch: int = 0

    @classmethod
    def parse(cls, text):
        if not re.fullmatch(NUMBERS, text):
            raise PickError(f"{text!r} is not a version")
        return cls(*map(int, text.split(".")))

    def __str__(self):
        return f"{self.major}.{self.minor}.{self.patch}"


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
                numbers = match[2].count(".") + 1
                top = Version(version.major, version.minor + 1) if numbers == 3 else Version(version.major + 1)
                parts += [(">=", version), ("<", top)]
            else:
                parts.append((sign, version))
        return cls(text, tuple(parts))

    def allows(self, version):
        return all(SIGNS[sign](version, other) for sign, other in self.parts)
