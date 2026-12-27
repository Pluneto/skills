import threading


class Cache:
    def __init__(self):
        self.lock = threading.Lock()
        self.answers = {}

    def get(self, user, path):
        with self.lock:
            return self.answers.get(user, {}).get(path)

    def put(self, user, path, answer):
        with self.lock:
            self.answers.setdefault(user, {})[path] = answer

    def forget(self, user):
        with self.lock:
            self.answers.pop(user, None)
