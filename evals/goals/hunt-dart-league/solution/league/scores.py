from fractions import Fraction

MINIMUM = 90


def average(points, darts):
    return Fraction(3 * points, darts) if darts else Fraction(0)


def shown(value):
    return int(value * 100 + Fraction(1, 2)) / 100


def table(teams, matches):
    rows = {team: {"team": team, "name": entry["name"], "played": 0, "won": 0, "drawn": 0, "lost": 0, "for": 0, "against": 0, "scored": 0, "darts": 0}
            for team, entry in teams.items()}
    for match in matches:
        home, away = match["legs"]
        for team, own, other in ((match["home"], home, away), (match["away"], away, home)):
            row = rows[team]
            row["played"] += 1
            row["won" if own > other else "lost" if own < other else "drawn"] += 1
            row["for"] += own
            row["against"] += other
        for player in match["players"]:
            rows[player["team"]]["scored"] += player["points"]
            rows[player["team"]]["darts"] += player["darts"]
    found = []
    for row in rows.values():
        points, mean = 2 * row["won"] + row["drawn"], average(row["scored"], row["darts"])
        found.append((-points, row["against"] - row["for"], -mean, row["name"], row["team"], {
            **{key: row[key] for key in ("team", "name", "played", "won", "drawn", "lost")},
            "legs": f"{row['for']}:{row['against']}", "points": points, "average": shown(mean)}))
    return [{"rank": rank, **entry[-1]} for rank, entry in enumerate(sorted(found, key=lambda entry: entry[:5]), 1)]


def players(matches):
    seen = {}
    for match in matches:
        for player in match["players"]:
            entry = seen.setdefault((player["name"], player["team"]), [0, 0])
            entry[0] += player["points"]
            entry[1] += player["darts"]
    ranked = sorted((-average(points, darts), name, team, darts) for (name, team), (points, darts) in seen.items() if darts >= MINIMUM)
    return [{"rank": rank, "name": name, "team": team, "darts": darts, "average": shown(-best)}
            for rank, (best, name, team, darts) in enumerate(ranked, 1)]
