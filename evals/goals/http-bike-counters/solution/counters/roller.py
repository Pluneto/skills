import threading

EVERY_SECONDS = 0.2


class Roller:
    def __init__(self, store):
        self.store = store
        self.stopping = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        while not self.stopping.wait(EVERY_SECONDS):
            self.store.delete_old_readings()

    def stop(self):
        self.stopping.set()
        self.thread.join()
