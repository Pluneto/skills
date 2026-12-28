import argparse

from desk.claims import forget
from desk.rules import today
from desk.store import Store

if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="desk.forget")
    ap.add_argument("--data", default="data")
    args = ap.parse_args()
    with Store(args.data).changing() as data:
        count = forget(data, today())
    print(f"forgot {count} claims")
