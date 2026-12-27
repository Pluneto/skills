import argparse

from .server import build

ap = argparse.ArgumentParser(prog="prices")
ap.add_argument("--port", type=int, default=8080)
ap.add_argument("--data", required=True)
args = ap.parse_args()
build(args.port, args.data).serve_forever()
