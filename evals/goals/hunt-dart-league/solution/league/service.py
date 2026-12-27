from league import Conflict, LeagueError, Unknown, clock, scores


def whole(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def read_legs(legs):
    if not isinstance(legs, list) or len(legs) != 2 or not all(map(whole, legs)) or not sum(legs):
        raise LeagueError("legs must be two whole numbers such as [5, 1]")
    return legs


def read_players(players, teams):
    if not isinstance(players, list):
        raise LeagueError("players must be a list")
    found = []
    for player in players:
        if not isinstance(player, dict) or not isinstance(player.get("name"), str) or not player["name"].strip():
            raise LeagueError("every player needs a name")
        if player.get("team") not in teams:
            raise LeagueError(f"{player['name']} is in none of the two teams")
        points, darts = player.get("points"), player.get("darts")
        if not whole(points) or not whole(darts) or not darts or points > 60 * darts:
            raise LeagueError(f"{player['name']} can't have {points} points with {darts} darts")
        found.append({"name": player["name"].strip(), "team": player["team"], "points": points, "darts": darts})
    return found


class Service:
    def __init__(self, store):
        self.store, self.tables, self.generation = store, {}, None

    def cached(self, kind, season, until, make):
        if self.generation != self.store.generation:
            self.tables, self.generation = {}, self.store.generation
        key = kind, season, until
        if key not in self.tables:
            self.tables[key] = make()
        return self.tables[key]

    def table(self, season, until=None):
        with self.store.lock:
            return self.cached("table", season, until, lambda: scores.table(self.store.teams, self.store.of_season(season, until)))

    def until(self, season, day):
        """The table as it stood at the end of a day, and how many matches were open then."""
        if clock.season_of(day) != season:
            raise LeagueError(f"{day} is not in season {season}")
        with self.store.lock:
            teams = len(self.store.teams)
            return self.table(season, day), teams * (teams - 1) - len(self.store.of_season(season, day))

    def players(self, season):
        with self.store.lock:
            return self.cached("players", season, None, lambda: scores.players(self.store.of_season(season)))

    def day(self, day):
        with self.store.lock:
            found = [match for match in self.store.matches.values() if match["day"] == day.isoformat()]
        return sorted(found, key=lambda match: (clock.read_moment(match["played"]), match["id"]))

    def match(self, name):
        with self.store.lock:
            found = self.store.find(name)
            if not found:
                raise Unknown(f"there is no match {name}")
            return found

    def report(self, data, by="http"):
        if not isinstance(data, dict):
            raise LeagueError("a match must be an object")
        with self.store.lock:
            return self.checked(data, by)

    def checked(self, data, by):
        home, away = data.get("home"), data.get("away")
        for team in (home, away):
            if team not in self.store.teams:
                raise LeagueError(f"there is no team {team}")
        if home == away:
            raise LeagueError("a team can't play against itself")
        clock.read_moment(data.get("played"))
        match = {"home": home, "away": away, "played": data["played"], "legs": read_legs(data.get("legs")),
                 "players": read_players(data.get("players", []), (home, away))}
        name = self.store.finished(match)["id"]
        if name in self.store.matches:
            raise Conflict(f"{name} has been reported already", name)
        self.store.record(by, "report", name, match)
        return self.store.matches[name]

    def correct(self, name, data):
        if not isinstance(data, dict):
            raise LeagueError("a correction must be an object")
        with self.store.lock:
            match = self.match(name)
            change = {"legs": read_legs(data.get("legs", match["legs"])),
                      "players": read_players(data.get("players", match["players"]), (match["home"], match["away"]))}
            self.store.record("http", "correct", match["id"], change)
            return self.store.matches[match["id"]]

    def delete(self, name):
        with self.store.lock:
            self.store.record("http", "delete", self.match(name)["id"])

    def rename(self, team, data):
        name = data.get("name") if isinstance(data, dict) else None
        with self.store.lock:
            if team not in self.store.teams:
                raise Unknown(f"there is no team {team}")
            if not isinstance(name, str) or not name.strip():
                raise LeagueError("a team needs a name")
            self.store.rename(team, name.strip())
        return {"team": team, "name": name.strip()}
