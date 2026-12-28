import argparse
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer, make_server

from hall.app import make_app


class Server(ThreadingMixIn, WSGIServer):
    daemon_threads = True


ap = argparse.ArgumentParser(prog="hall")
ap.add_argument("--data", default="data")
ap.add_argument("--port", type=int, default=8000)
args = ap.parse_args()
with make_server("127.0.0.1", args.port, make_app(args.data), server_class=Server) as server:
    print(f"http://127.0.0.1:{server.server_port}/", flush=True)
    server.serve_forever()
