class LeagueError(Exception):
    status = 422


class Unknown(LeagueError):
    status = 404


class Conflict(LeagueError):
    status = 409

    def __init__(self, message, match):
        super().__init__(message)
        self.match = match
