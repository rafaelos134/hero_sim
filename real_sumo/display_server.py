#!/usr/bin/env python3
"""Projector display for the real-robot sumo arena (standard library only).

Serves a full-screen page for the projector (Chrome kiosk on the projector's monitor) that polls
/scene and draws it. Other programs set the scene with POST /scene (JSON).

Scene format (all keys optional):
  {"bg": "#000",
   "H": 3x3 list, arena metres -> projector pixels (from calibrate_projector.py); without it, items are in pixels,
   "items": [
     {"t": "rect",   "x":.., "y":.., "w":.., "h":.., "fill": "#fff"},          # pixels (calibration)
     {"t": "circle", "x":.., "y":.., "r":.., "stroke": "#fff", "width": px, "fill": null},  # metres if H
     {"t": "line",   "pts": [[x, y], ...], "stroke": "#fff", "width": px},
     {"t": "text",   "x":.., "y":.., "text": "...", "fill": "#fff", "size": px}
   ]}

    python3 display_server.py [--port 8095]
"""
import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><title>sumo-projector</title>
<style>html,body{margin:0;height:100%;background:#000;overflow:hidden;cursor:none}canvas{display:block}</style>
</head><body><canvas id="c"></canvas><script>
const c=document.getElementById('c'),g=c.getContext('2d');let ver=-1,scene={};
function fit(){c.width=innerWidth;c.height=innerHeight;draw()}
addEventListener('resize',fit);
function P(H,x,y){if(!H)return[x,y];const w=H[2][0]*x+H[2][1]*y+H[2][2];
 return[(H[0][0]*x+H[0][1]*y+H[0][2])/w,(H[1][0]*x+H[1][1]*y+H[1][2])/w]}
function draw(){const H=scene.H||null;g.setTransform(1,0,0,1,0,0);g.fillStyle=scene.bg||'#000';g.fillRect(0,0,c.width,c.height);
 for(const it of scene.items||[]){g.lineWidth=it.width||4;g.strokeStyle=it.stroke||'#fff';g.fillStyle=it.fill||'#fff';
  if(it.t==='rect'){g.fillRect(it.x,it.y,it.w,it.h)}
  else if(it.t==='circle'){g.beginPath();for(let k=0;k<=96;k++){const a=k/96*2*Math.PI,p=P(H,it.x+it.r*Math.cos(a),it.y+it.r*Math.sin(a));k?g.lineTo(p[0],p[1]):g.moveTo(p[0],p[1])}
   if(it.fill)g.fill();if(it.stroke!==null)g.stroke()}
  else if(it.t==='line'){g.beginPath();it.pts.forEach((q,k)=>{const p=P(H,q[0],q[1]);k?g.lineTo(p[0],p[1]):g.moveTo(p[0],p[1])});
   if(it.close)g.closePath();if(it.fill)g.fill();g.stroke()}
  else if(it.t==='text'){const p=P(H,it.x,it.y);g.font=(it.size||40)+'px sans-serif';g.textAlign=it.align||'center';g.fillText(it.text,p[0],p[1])}}}
async function poll(){try{const r=await fetch('/scene?v='+ver);if(r.status===200){const j=await r.json();ver=j.ver;scene=j.scene;draw()}}catch(e){}
 setTimeout(poll,50)}
fit();poll();
</script></body></html>"""

state = {"ver": 0, "scene": {"bg": "#000", "items": []}}
lock = threading.Condition()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path.startswith("/scene"):
            try:
                have = int(self.path.split("v=")[1]) if "v=" in self.path else -1
            except ValueError:
                have = -1
            with lock:  # long poll: answer when the scene changes (or after 1 s)
                if have == state["ver"]:
                    lock.wait(1.0)
                if have == state["ver"]:
                    return self._send(204, b"")
                return self._send(200, json.dumps(state))
        if self.path in ("/", "/index.html"):
            return self._send(200, PAGE, "text/html; charset=utf-8")
        self._send(404, '{"err":"not found"}')

    def do_POST(self):
        if self.path != "/scene":
            return self._send(404, '{"err":"not found"}')
        n = int(self.headers.get("Content-Length", 0))
        try:
            scene = json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError as e:
            return self._send(400, json.dumps({"err": str(e)}))
        with lock:
            state["ver"] += 1
            state["scene"] = scene
            lock.notify_all()
        self._send(200, json.dumps({"ok": True, "ver": state["ver"]}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8095)
    a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print("projector page: http://127.0.0.1:%d/" % a.port, flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
