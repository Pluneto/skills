class Refused(Exception):
    def __init__(self, code, text, **more):
        super().__init__(text)
        self.code = code
        self.more = more
