"""Optional HTTP view of the simulation (top-down canvas, reset and goal clicks).

The full Docker setup serves it on port 8765; the student kit leaves this module
out and uses the Genesis window instead.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WEB = Path(__file__).resolve().parent / "web"


def start_web(hub, host: str, port: int) -> ThreadingHTTPServer:
    """Serve the web view of `hub` (a server.Hub) on host:port in a daemon thread."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # silence per-request logging
            pass

        def _send(self, body: bytes, ctype: str, code: int = 200):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self._send((WEB / "index.html").read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/layout":
                self._send(hub.layout, "application/json")
            elif self.path == "/state":
                self._send(hub.latest, "application/json")
            else:
                self._send(b"not found", "text/plain", 404)

        def do_POST(self):
            if self.path == "/reset":
                hub.reset_requested = True
                self._send(b"ok", "text/plain")
            elif self.path == "/goal":
                try:
                    body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                    hub.world.scenario.set_goal(int(body["id"]), float(body["x"]), float(body["y"]))
                    self._send(b"ok", "text/plain")
                except (ValueError, KeyError, TypeError):
                    self._send(b"bad request", "text/plain", 400)
            else:
                self._send(b"not found", "text/plain", 404)

    server = ThreadingHTTPServer((host, port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
