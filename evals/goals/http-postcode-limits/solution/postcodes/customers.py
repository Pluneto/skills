import json
from pathlib import Path


class Customers:
    def __init__(self, path):
        self.by_name = json.loads(Path(path).read_text())
        self.by_key = {key: name for name, customer in self.by_name.items() for key in customer["keys"]}

    def find(self, key):
        return self.by_key.get(key)

    def limits(self, name):
        customer = self.by_name[name]
        return customer.get("per_minute"), customer.get("per_day")
