class CueError(Exception):
    pass


class Problems(Exception):
    def __init__(self, found):
        super().__init__(f"{len(found)} problems")
        self.found = sorted(found)
