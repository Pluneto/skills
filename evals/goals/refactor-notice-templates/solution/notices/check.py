class TemplateError(Exception):
    def __init__(self, line, problem):
        super().__init__(f"line {line}: {problem}")
