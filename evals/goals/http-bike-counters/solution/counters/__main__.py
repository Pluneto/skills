import argparse

from .server import Server
from .store import Store


def main():
    ap = argparse.ArgumentParser(prog="counters")
    commands = ap.add_subparsers(dest="action", required=True)
    serve = commands.add_parser("serve")
    serve.add_argument("--db", default="counters.db")
    serve.add_argument("--port", type=int, default=8080)
    commands.add_parser("repair").add_argument("--db", default="counters.db")
    args = ap.parse_args()
    if args.action == "repair":
        store = Store(args.db)
        print(f"corrected {store.repair()} hours")
        store.close()
        return
    server = Server(args.db, args.port)
    print(f"listening on http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
