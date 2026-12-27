import argparse
from wsgiref.simple_server import make_server

from survey.app import make_app

ap = argparse.ArgumentParser(prog="survey")
ap.add_argument("form")
ap.add_argument("--answers", default="answers.csv")
ap.add_argument("--port", type=int, default=8000)
args = ap.parse_args()
with make_server("127.0.0.1", args.port, make_app(args.form, args.answers)) as server:
    print(f"http://127.0.0.1:{server.server_port}/", flush=True)
    server.serve_forever()
