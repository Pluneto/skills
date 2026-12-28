import argparse

from .server import Server


def main():
    ap = argparse.ArgumentParser(prog="market")
    ap.add_argument("--db", default="market.db")
    ap.add_argument("--port", type=int, default=8080)
    args = ap.parse_args()
    server = Server(args.db, args.port)
    print(f"listening on http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
