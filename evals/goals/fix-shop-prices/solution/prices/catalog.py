import json
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from .pricing import moment


class Catalog:
    def __init__(self, path):
        self.path = Path(path)
        self.delay = float(os.environ.get("PRICES_DB_DELAY", "0.03"))
        self.lock = threading.Lock()
        self.data = json.loads(self.path.read_text(encoding="utf-8"))
        for part in ("products", "shops", "promotions"):
            self.data.setdefault(part, [])
        self.revision = 1

    def products(self, category=None):
        found = [p for p in self.data["products"] if category is None or p.get("category") == category]
        time.sleep(self.delay)
        return found

    def product(self, sku):
        return next((p for p in self.products() if p["sku"] == sku), None)

    def shop(self, shop_id):
        wanted = shop_id.strip().lower()
        return next((s for s in self.data["shops"] if s["id"].strip().lower() == wanted), None)

    def rate(self, currency):
        return self.data["rates"].get(currency)

    def state(self):
        now = datetime.now(timezone.utc)
        with self.lock:
            return self.revision, tuple(moment(p["from"]) <= now < moment(p["until"]) for p in self.data["promotions"])

    def promotions(self, sku):
        return [p for p in self.data["promotions"] if p["sku"] == sku]

    def change(self, part, key, value, fields, needed=()):
        with self.lock:
            row = next((r for r in self.data[part] if r[key].strip().lower() == value.strip().lower()), None)
            for name in needed:
                if name not in {**(row or {}), **fields}:
                    raise KeyError(name)
            if row is None:
                row = {key: value}
                self.data[part].append(row)
            row.update(fields)
            self.save()

    def set_rate(self, currency, rate):
        with self.lock:
            self.data["rates"][currency] = rate
            self.save()

    def add_promotion(self, promotion):
        with self.lock:
            self.data["promotions"].append(promotion)
            self.save()

    def save(self):
        self.revision += 1
        draft = self.path.with_suffix(".tmp")
        draft.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(draft, self.path)
