import threading
from collections import OrderedDict

LIMIT = 100


class Cache:
    def __init__(self, limit=LIMIT):
        self.limit = limit
        self.lock = threading.Lock()
        self.answers = OrderedDict()

    def get(self, key):
        with self.lock:
            if key in self.answers:
                self.answers.move_to_end(key)
            return self.answers.get(key)

    def put(self, key, answer):
        with self.lock:
            self.answers[key] = answer
            self.answers.move_to_end(key)
            while len(self.answers) > self.limit:
                self.answers.popitem(last=False)

    def drop(self, prefix):
        with self.lock:
            for key in [k for k in self.answers if k[0].startswith(prefix)]:
                del self.answers[key]

    def __len__(self):
        return len(self.answers)
