import threading


class Cache:
    def __init__(self):
        self.lock = threading.Lock()
        self.answers = {}
        self.version = 0

    def get(self, user, path):
        with self.lock:
            return self.answers.get((user, path)), self.version

    def put(self, user, path, answer, version):
        with self.lock:
            if version == self.version:
                self.answers[user, path] = answer

    def forget(self):
        with self.lock:
            self.answers.clear()
            self.version += 1
