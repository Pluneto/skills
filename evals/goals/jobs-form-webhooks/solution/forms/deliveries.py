import threading

from . import clock, hooks
from .store import NotFound

DELAYS = (60, 300, 1800, 7200)
LOOK_EVERY = 0.05
PER_HOOK = 3


class Sender:
    def __init__(self, store):
        self.store = store
        self.lock = threading.Lock()
        self.busy = {}
        self.stopping = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def stop(self):
        self.stopping.set()
        self.thread.join()

    def run(self):
        while not self.stopping.wait(LOOK_EVERY):
            for delivery in self.store.due_deliveries(clock.now()):
                with self.lock:
                    running = self.busy.setdefault(delivery["hook_id"], set())
                    if delivery["id"] in running or len(running) >= PER_HOOK:
                        continue
                    running.add(delivery["id"])
                threading.Thread(target=self.attempt, args=(delivery,), daemon=True).start()

    def attempt(self, delivery):
        try:
            hook = self.store.hook(delivery["hook_id"])
            submission = self.store.submission(delivery["submission_id"])
            body = hooks.message(self.store.form(submission["form_id"]), submission)
            if hook["active"]:
                self.record(delivery, *hooks.send(hook, body, delivery["id"]))
        except NotFound:
            pass
        finally:
            with self.lock:
                self.busy[delivery["hook_id"]].discard(delivery["id"])

    def record(self, delivery, status, retry_after):
        if self.stopping.is_set():
            return
        if retry_after:
            self.store.hold_hook(delivery["hook_id"], clock.now() + retry_after)
        if 200 <= status < 300:
            self.store.record_attempt(delivery["id"], "delivered", None)
        elif status == 410:
            self.store.record_attempt(delivery["id"], "waiting", None)
            self.store.drop_hook(delivery["hook_id"])
        elif delivery["round_attempts"] >= len(DELAYS):
            self.store.record_attempt(delivery["id"], "failed", None)
        else:
            self.store.record_attempt(delivery["id"], "waiting", clock.now() + DELAYS[delivery["round_attempts"]])
