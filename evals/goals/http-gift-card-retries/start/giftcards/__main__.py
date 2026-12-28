import argparse
import json
from pathlib import Path

from .server import Server


def main():
    ap = argparse.ArgumentParser(prog="giftcards")
    ap.add_argument("--db", default="giftcards.db")
    ap.add_argument("--shops", default="shops.json")
    ap.add_argument("--port", type=int, default=8080)
    args = ap.parse_args()
    server = Server(args.db, json.loads(Path(args.shops).read_text()), args.port)
    print(f"listening on http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
