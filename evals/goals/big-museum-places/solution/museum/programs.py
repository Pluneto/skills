import json
import sqlite3
import sys

from .errors import NotFound, Refused


def guarded(work):
    try:
        return work() or 0
    except json.JSONDecodeError as problem:
        print(f"the collection can't be read: {problem}", file=sys.stderr)
    except (NotFound, Refused, ValueError, OSError, sqlite3.Error) as problem:
        print(problem, file=sys.stderr)
    return 2
