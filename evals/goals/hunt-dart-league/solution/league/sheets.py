import csv
from pathlib import Path

from league import LeagueError, clock

COLUMNS = ["played", "home", "away", "legs", "player", "team", "points", "darts"]


def number(text):
    return int(text) if text.strip().isdecimal() else text


def read(path):
    try:
        lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError) as error:
        raise LeagueError(f"{path}: {getattr(error, 'strerror', None) or 'is not UTF-8'}") from None
    rows = csv.reader(lines, delimiter=";")
    if next(rows, None) != COLUMNS:
        raise LeagueError(f"{path}:1: the first line must be {';'.join(COLUMNS)}")
    matches = {}
    for number_of_line, row in enumerate(rows, 2):
        if not row:
            continue
        played, home, away, legs, player, team, points, darts = [cell.strip() for cell in (row + [""] * 8)[:8]]
        key = played, home, away
        if key not in matches:
            matches[key] = number_of_line, {"home": home, "away": away, "played": played,
                                            "legs": [number(part) for part in legs.split(":")], "players": []}
        matches[key][1]["players"].append({"name": player, "team": team, "points": number(points), "darts": number(darts)})
    return list(matches.values())


def load(service, path):
    problems, matches = [], read(path)
    for line, match in matches:
        try:
            service.report({**match, "played": clock.from_the_pub(match["played"], service.store.zone)}, by="import")
        except LeagueError as error:
            problems.append(f"{path}:{line}: {error}")
    return problems, len(matches) - len(problems)
