import json
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
EXT_ID = open('tools/keys/extension.id.txt').read().strip()
ORIGIN = f"chrome-extension://{EXT_ID}"; TOKEN = "spike-token-123"
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body=b""):
        self.send_response(code); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def _auth(self):
        o = self.headers.get("Origin")
        if o != ORIGIN: print("REJECT origin", o, flush=True); self._send(403); return False
        if self.headers.get("X-CVora-Token") != TOKEN: print("REJECT token", flush=True); self._send(401); return False
        return True
    def do_GET(self):
        if self.path.startswith("/fixture"):
            b = b"<html><body><h1>Senior Data Engineer</h1><p>Acme</p></body></html>"
            self.send_response(200); self.send_header("Content-Type","text/html"); self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b); return
        if self.path.startswith("/v1/log") and self._auth(): print("SW saw status", self.path, flush=True); self._send(204)
    def do_POST(self):
        if not self._auth(): return
        n = int(self.headers.get("Content-Length", 0)); data = json.loads(self.rfile.read(n))
        print("ACCEPT", data, flush=True); self._send(200, b"{}")
ThreadingHTTPServer(("127.0.0.1", 47821), H).serve_forever()
