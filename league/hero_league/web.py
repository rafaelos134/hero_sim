"""The league's web page (read-only): standings, teams and checks, matches with logs, live view.

    /                      the page (web/index.html)
    /api/state             everything the page shows, as JSON
    /logs/<id>/<file>      blue.log, red.log or sim.log of a match
    /live/?m=<id>          the simulator's web view of a running match (the latest if no id)
"""

from __future__ import annotations

import json
import re
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .repos import ROOT

WEB = Path(__file__).resolve().parent / "web"
SIM_VIEW = ROOT / "sim" / "psr_sim" / "web" / "index.html"
LOG_FILES = {"blue.log", "red.log", "sim.log"}


def live_page() -> bytes:
    """The simulator's own web view, reading layout and state through the league."""
    html = SIM_VIEW.read_text(encoding="utf-8")
    html = html.replace("fetch('/layout')", "fetch('layout' + location.search)")
    html = html.replace("fetch('/state')", "fetch('state' + location.search)")
    html = html.replace('<button id="reset">', '<button id="reset" hidden>')  # spectators cannot reset
    return html.encode()


def serve(league, host: str, port: int) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, body: bytes, ctype: str, code: int = 200):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            url = urlparse(self.path)
            path, query = url.path, parse_qs(url.query)
            if path in ("/", "/index.html"):
                self._send((WEB / "index.html").read_bytes(), "text/html; charset=utf-8")
            elif path == "/api/state":
                self._send(json.dumps(league.snapshot()).encode(), "application/json")
            elif m := re.fullmatch(r"/logs/(\d{5})/([a-z]+\.log)", path):
                f = league.dir / "matches" / m.group(1) / m.group(2)
                if m.group(2) in LOG_FILES and f.is_file():
                    self._send(f.read_bytes()[-2_000_000:], "text/plain; charset=utf-8")
                else:
                    self._send(b"no such log (the match may still be running)", "text/plain", 404)
            elif path in ("/live", "/live/"):
                self._send(live_page(), "text/html; charset=utf-8")
            elif path in ("/live/layout", "/live/state"):
                port = league.live_port((query.get("m") or [None])[0])
                if port is None:
                    self._send(b'{"error": "no match is being played now"}', "application/json", 404)
                    return
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/{path.rsplit('/', 1)[1]}", timeout=2) as r:
                        self._send(r.read(), "application/json")
                except OSError:
                    self._send(b'{"error": "the match just ended"}', "application/json", 503)
            else:
                self._send(b"not found", "text/plain", 404)

        def do_POST(self):  # the live view has reset / goal buttons: not for spectators
            self._send(b"read-only", "text/plain", 403)

    server = ThreadingHTTPServer((host, port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
