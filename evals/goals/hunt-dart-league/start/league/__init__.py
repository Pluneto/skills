class LeagueError(Exception):
    status = 422


class Unknown(LeagueError):
    status = 404


class Conflict(LeagueError):
    status = 409
