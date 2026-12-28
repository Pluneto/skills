import argparse

from .customers import Customers
from .server import Server


def main():
    ap = argparse.ArgumentParser(prog="postcodes")
    ap.add_argument("--db", default="usage.db")
    ap.add_argument("--customers", default="customers.json")
    ap.add_argument("--port", type=int, default=8080)
    args = ap.parse_args()
    server = Server(args.db, Customers(args.customers), args.port)
    print(f"listening on http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
