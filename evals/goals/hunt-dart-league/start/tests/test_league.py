import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path

from league.server import Handler
from league.service import Service
from league.store import Store

PROJECT = Path(__file__).resolve().parent.parent
LEAGUE = {"name": "Dart league", "zone": "Europe/Vienna", "teams": {"kestrels": {"name": "Kestrels"}, "otters": {"name": "Otters"}, "herons": {"name": "Herons"}}}


def match(home="kestrels", away="otters", played="2026-03-06T20:00:00+01:00", legs=(5, 1), points=1503, darts=75):
    return {"home": home, "away": away, "played": played, "legs": list(legs),
            "players": [{"name": "Jo Hale", "team": home, "points": points, "darts": darts}]}


class LeagueTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        (self.folder / "league.json").write_text(json.dumps(LEAGUE))
        self.start()

    def start(self):
        handler = type("TestHandler", (Handler,), {"service": Service(Store(self.folder))})
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = server.server_port
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def call(self, method, path, data=None, headers=None):
        line = HTTPConnection("127.0.0.1", self.port, timeout=60)
        self.addCleanup(line.close)
        line.request(method, path, None if data is None else json.dumps(data), headers or {})
        reply = line.getresponse()
        text = reply.read()
        self.etag = reply.headers.get("ETag")
        return reply.status, json.loads(text) if text else None

    def table(self, season=2026):
        return [(row["team"], row["points"], row["legs"]) for row in self.call("GET", f"/table?season={season}")[1]["rows"]]


class Matches(LeagueTest):
    def test_report_and_read(self):
        status, made = self.call("POST", "/matches", match())
        self.assertEqual((status, made["season"], made["day"]), (201, 2026, "2026-03-06"))
        self.assertEqual(self.call("GET", f"/matches/{made['id']}"), (200, made))
        self.assertEqual(self.call("GET", "/days/2026-03-06")[1]["matches"], [made])
        self.assertEqual(self.call("POST", "/matches", match())[0], 409)

    def test_wrong_input(self):
        for wrong in (match(away="kestrels"), match(home="owls"), match(legs=(5,)), match(points=4501), match(played="2026-03-06T20:00:00"), []):
            self.assertEqual(self.call("POST", "/matches", wrong)[0], 422, wrong)
        self.assertEqual(self.call("GET", "/table?season=x")[0], 422)
        self.assertEqual(self.call("GET", "/matches/none")[0], 404)

    def test_correct_and_delete(self):
        made = self.call("POST", "/matches", match(legs=(1, 5)))[1]
        self.assertEqual(self.call("PUT", f"/matches/{made['id']}", {"legs": [5, 1]})[1], {**made, "legs": [5, 1]})
        self.assertEqual(self.call("DELETE", f"/matches/{made['id']}")[0], 204)
        self.assertEqual(self.call("GET", f"/matches/{made['id']}")[0], 404)

    def test_everything_is_there_after_a_restart(self):
        made = self.call("POST", "/matches", match())[1]
        self.start()
        self.assertEqual(self.call("GET", f"/matches/{made['id']}")[1], made)
        (self.folder / "matches.json").unlink()
        self.start()
        self.assertEqual(self.call("GET", f"/matches/{made['id']}")[1], made)


class Tables(LeagueTest):
    def test_table(self):
        self.assertEqual(self.table(), [("herons", 0, "0:0"), ("kestrels", 0, "0:0"), ("otters", 0, "0:0")])
        self.call("POST", "/matches", match())
        self.call("POST", "/matches", match("otters", "herons", legs=(4, 4)))
        self.assertEqual(self.table(), [("kestrels", 2, "5:1"), ("herons", 1, "4:4"), ("otters", 1, "5:9")])
        self.assertEqual(self.table(2025)[0][1], 0)

    def test_players(self):
        self.call("POST", "/matches", match())
        self.assertEqual(self.call("GET", "/players?season=2026")[1]["players"], [])
        self.call("POST", "/matches", match("kestrels", "herons"))
        self.assertEqual(self.call("GET", "/players?season=2026")[1]["players"],
                         [{"rank": 1, "name": "Jo Hale", "team": "kestrels", "darts": 150, "average": 60.12}])

    def test_etag(self):
        self.call("GET", "/table?season=2026")
        self.assertEqual(self.call("GET", "/table?season=2026", headers={"If-None-Match": self.etag}), (304, None))
        old = self.etag
        self.call("POST", "/matches", match())
        self.assertEqual(self.call("GET", "/table?season=2026", headers={"If-None-Match": old})[0], 200)


class Commands(LeagueTest):
    def league(self, *args):
        run = subprocess.run([sys.executable, "-m", "league", *map(str, args)], capture_output=True, text=True, cwd=PROJECT, timeout=60)
        return run.returncode, run.stdout, run.stderr

    def test_import_and_table(self):
        sheet = self.folder / "sheet.csv"
        sheet.write_text("played;home;away;legs;player;team;points;darts\n2026-03-06 20:00;kestrels;otters;5:1;Jo Hale;kestrels;1503;75\n"
                         "2026-03-06 20:00;kestrels;otters;5:1;Ana Reis;otters;1220;78\n2026-03-07 20:00;owls;otters;5:1;Jo Hale;owls;1503;75\n")
        self.assertEqual(self.league("import", "--data", self.folder, sheet), (1, "", f"{sheet}:4: there is no team owls\n"))
        self.assertEqual(self.league("table", "--data", self.folder, "--season", 2026)[1],
                         "1. Kestrels  2 pts  5:1  60.12\n2. Herons  0 pts  0:0  0.00\n3. Otters  0 pts  1:5  46.92\n")
