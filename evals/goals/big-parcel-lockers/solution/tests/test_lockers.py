import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from lockers import parcels
from lockers.nightly import run
from lockers.parcels import Refused
from lockers.report import report
from lockers.store import Store


class Lockers(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.path = self.folder / "data.json"
        self.path.write_text(json.dumps({
            "zone": "America/Halifax",
            "lockers": [{"number": 1, "size": "L"}, {"number": 2, "size": "S", "broken": True}, {"number": 3, "size": "S"},
                        {"number": 4, "size": "M"}],
            "parcels": [],
        }))
        self.numbers = self.folder / "numbers"
        self.numbers.write_text("482913\n555666\n700001\n800002\n")
        names = {"LOCKERS_CLOCK": str(self.folder / "clock"), "LOCKERS_NUMBERS": str(self.numbers)}
        patch = mock.patch.dict(os.environ, names)
        patch.start()
        self.addCleanup(patch.stop)
        self.at("2026-11-03T15:00:00Z")
        self.store = Store(self.path)

    def at(self, moment):
        (self.folder / "clock").write_text(moment)

    def outbox(self):
        return [json.loads(line) for line in self.store.outbox.read_text().splitlines()]

    def refused(self, *call):
        with self.assertRaises(Refused) as caught:
            call[0](*call[1:])
        return caught.exception.status, caught.exception.answer

    def test_drop_off_and_open(self):
        self.assertEqual(parcels.drop_off(self.store, "S", "Ann", "+1"), {"id": 1, "locker": 3, "code": "482913"})
        self.assertEqual(self.outbox()[0]["text"], "Your parcel is in locker 3. Code: 482913")
        self.assertEqual(parcels.open_door(self.store, "482913"), {"locker": 3, "parcel": 1, "fee": "0.00"})
        self.assertEqual(self.refused(parcels.open_door, self.store, "482913"), (404, {"error": "unknown code"}))

    def test_smallest_locker_that_fits(self):
        found = [parcels.drop_off(self.store, "S", "Ann", "+1")["locker"] for _ in range(3)]
        self.assertEqual(found, [3, 4, 1])
        self.assertEqual(self.refused(parcels.drop_off, self.store, "S", "Ann", "+1"), (409, {"error": "no free locker"}))
        self.assertEqual([locker["free"] for locker in parcels.wall(self.store)], [False] * 4)

    def test_bad_requests(self):
        self.assertEqual(self.refused(parcels.drop_off, self.store, "XL", "Ann", "+1")[0], 400)
        self.assertEqual(self.refused(parcels.drop_off, self.store, "S", " ", "+1")[0], 400)

    def test_fee(self):
        parcels.drop_off(self.store, "S", "Ann", "+1")
        self.at("2026-11-08T15:00:00Z")
        self.assertEqual(parcels.one(self.store, 1)["fee"], "1.00")
        self.assertEqual(self.refused(parcels.open_door, self.store, "482913"), (402, {"error": "fee due", "fee": "1.00"}))
        self.assertEqual(parcels.open_door(self.store, "482913", "1.00")["fee"], "1.00")
        self.assertEqual(report(self.store, "2026-11"), "id,collected,days,fee,extended\n1,2026-11-08,5,1.00,no\ntotal,,,1.00,\n")

    def test_reminders_and_expiry(self):
        parcels.drop_off(self.store, "S", "Ann", "+1")
        kinds = []
        for day in range(3, 12):
            self.at(f"2026-11-{day:02}T15:00:00Z")
            before = len(self.outbox())
            result = run(self.store)
            self.store = self.store.fresh()
            kinds.append((day - 3, [m["kind"] for m in self.outbox()[before:]], result[1]))
        self.assertEqual([k for k in kinds if k[1] or k[2]], [(3, ["first"], 0), (6, ["final"], 0), (8, [], 1)])
        self.assertEqual(self.refused(parcels.open_door, self.store, "482913"), (410, {"error": "expired"}))
        self.assertFalse(parcels.wall(self.store)[2]["free"])
        self.assertEqual(parcels.empty(self.store, 3), {"locker": 3, "parcel": 1})
        self.assertTrue(parcels.wall(self.store)[2]["free"])

    def test_office(self):
        parcels.drop_off(self.store, "S", "Ann", "+1")
        parcels.drop_off(self.store, "M", "Bo", "+2")
        self.assertEqual([p["name"] for p in parcels.find(self.store)], ["Ann", "Bo"])
        self.assertEqual([p["name"] for p in parcels.find(self.store, code="555666")], ["Bo"])
        self.assertEqual(parcels.find(self.store, state="collected"), [])

    def add(self, ident, code, arrived="2026-11-03T15:00:00Z", **more):
        self.store.parcels.append({"id": ident, "name": "Cy", "phone": "+3", "size": "S", "locker": 3, "code": code,
                                   "arrived": arrived, "closed": None, **more})
        self.store.save()

    def test_codes_have_six_digits_and_are_unique(self):
        self.add(1, 4512)
        self.numbers.write_text("4512\n77\n")
        self.assertEqual(parcels.drop_off(self.store, "S", "Ann", "+1")["code"], "000077")
        self.assertEqual(parcels.one(self.store, 1)["code"], "004512")
        self.assertEqual(parcels.open_door(self.store, 4512)["parcel"], 1)

    def test_two_parcels_with_one_code(self):
        self.add(1, "111222"), self.add(2, 111222)
        self.assertEqual(self.refused(parcels.open_door, self.store, "111222"), (409, {"error": "code not unique"}))
        self.assertEqual(parcels.renew_code(self.store, 2), {"id": 2, "code": "482913"})
        self.assertEqual(self.outbox()[-1]["text"], "New code for locker 3: 482913")
        self.assertEqual(parcels.open_door(self.store, "111222")["parcel"], 1)
        self.assertEqual([p["id"] for p in parcels.find(self.store, code="111222")], [1, 2])
        self.assertEqual(self.refused(parcels.renew_code, self.store, 1), (409, {"error": "not waiting"}))

    def test_days_are_days_at_the_wall(self):
        self.add(1, "111222")
        self.at("2026-11-07T01:30:00Z")
        self.assertEqual((parcels.one(self.store, 1)["days"], parcels.one(self.store, 1)["fee"]), (3, "0.00"))
        self.at("2026-11-11T03:59:00Z")
        self.assertEqual(parcels.one(self.store, 1)["state"], "waiting")
        self.at("2026-11-11T04:00:00Z")
        self.assertEqual(parcels.one(self.store, 1)["state"], "expired")

    def test_extend(self):
        self.add(1, "111222", reminders=["first"])
        self.at("2026-11-09T15:00:00Z")
        self.assertEqual(run(self.store), (1, 0))
        self.store = self.store.fresh()
        for days in (0, 8, "3", True, None):
            self.assertEqual(self.refused(parcels.extend, self.store, 1, days), (400, {"error": "bad days"}))
        self.assertEqual(parcels.extend(self.store, 1, 3), {"id": 1, "last_day": "2026-11-13"})
        self.assertEqual(self.refused(parcels.extend, self.store, 1, 3), (409, {"error": "already extended"}))
        sent = []
        for day in range(9, 16):
            self.at(f"2026-11-{day:02}T15:00:00Z")
            sent.append(run(self.store))
        self.assertEqual(sent, [(0, 0), (0, 0), (0, 0), (1, 0), (0, 0), (0, 1), (0, 0)])

    def test_nightly_job_reads_the_newest_data(self):
        self.add(1, "111222"), self.add(2, "333444", reminded=True)
        self.at("2026-11-06T15:00:00Z")
        with self.store.changing() as other:
            parcels.open_door(other, "111222")
        self.assertEqual(run(self.store), (0, 0))
        self.assertEqual(parcels.one(self.store.fresh(), 1)["state"], "collected")

    def test_old_parcel(self):
        self.store.parcels.append({"id": 5, "name": "Cy", "phone": "+3", "size": "S", "locker": 3, "code": 123456,
                                   "arrived": "2026-11-03T15:00:00Z", "closed": None})
        self.assertEqual(parcels.one(self.store, 5)["state"], "waiting")
        self.assertEqual(parcels.open_door(self.store, "123456")["parcel"], 5)


if __name__ == "__main__":
    unittest.main()
