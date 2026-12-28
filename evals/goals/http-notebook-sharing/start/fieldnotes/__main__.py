import argparse
import json
from pathlib import Path

from .server import Server


def main():
    ap = argparse.ArgumentParser(prog="fieldnotes")
    ap.add_argument("--db", default="fieldnotes.db")
    ap.add_argument("--users", default="users.json")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--max-pages", type=int, default=500)
    args = ap.parse_args()
    server = Server(args.db, json.loads(Path(args.users).read_text()), args.port, args.max_pages)
    print(f"listening on http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
