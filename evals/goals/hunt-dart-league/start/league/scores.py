MINIMUM = 90


def average(points, darts):
    return round(points / darts * 3, 2) if darts else 0


def mean(values):
    return round(sum(values) / len(values), 2) if values else 0


def table(teams, matches):
    rows = {team: {"team": team, "name": entry["name"], "played": 0, "won": 0, "drawn": 0, "lost": 0, "for": 0, "against": 0}
            for team, entry in teams.items()}
    averages = {team: [] for team in teams}
    for match in matches:
        home, away = match["legs"]
        for team, own, other in ((match["home"], home, away), (match["away"], away, home)):
            row = rows[team]
            row["played"] += 1
            row["won" if own > other else "lost" if own < other else "drawn"] += 1
            row["for"] += own
            row["against"] += other
        for player in match["players"]:
            averages[player["team"]].append(average(player["points"], player["darts"]))
    found = []
    for team, row in rows.items():
        ahead = row["for"] - row["against"]
        points = 2 * row["won"] + row["drawn"]
        found.append((-points, -ahead, -mean(averages[team]), row["name"], {
            **{key: row[key] for key in ("team", "name", "played", "won", "drawn", "lost")},
            "legs": f"{row['for']}:{row['against']}", "points": points, "average": mean(averages[team])}))
    return [{"rank": rank, **row} for rank, (*_, row) in enumerate(sorted(found, key=lambda entry: entry[:4]), 1)]


def players(matches):
    seen = {}
    for match in matches:
        for player in match["players"]:
            entry = seen.setdefault((player["name"], player["team"]), {"darts": 0, "averages": []})
            entry["darts"] += player["darts"]
            entry["averages"].append(average(player["points"], player["darts"]))
    ranked = [(-mean(entry["averages"]), name, team, entry["darts"]) for (name, team), entry in seen.items() if entry["darts"] >= MINIMUM]
    return [{"rank": rank, "name": name, "team": team, "darts": darts, "average": -best}
            for rank, (best, name, team, darts) in enumerate(sorted(ranked), 1)]
