import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from seeds.site import respond

ap = argparse.ArgumentParser(prog="seeds")
ap.add_argument("file")
ap.add_argument("--port", type=int, default=8000)
args = ap.parse_args()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        status, kind, text = respond(self.path, args.file)
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
    print(f"http://127.0.0.1:{server.server_port}/", flush=True)
    server.serve_forever()
