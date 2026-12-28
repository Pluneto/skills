class Refused(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status = status
        self.code = code


def not_found():
    return Refused(404, "not_found")


def invalid(field):
    return Refused(422, f"invalid_{field}")
