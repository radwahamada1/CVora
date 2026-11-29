"""Local bridge between the browser extension and the desktop app.

Security model:
  * listens on 127.0.0.1 only (never reachable from the network)
  * POST only, JSON only, 256 KB body cap
  * Origin must be the CVora extension (fixed ID from the manifest key);
    GET/no-Origin/other-origin requests are refused, so web pages cannot call it
  * every request carries the pairing token the user copied from the app
  * payloads are validated with pydantic before anything else sees them"""
from __future__ import annotations

import hmac
import json
import logging
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable, Literal

from pydantic import BaseModel, Field, ValidationError

from . import __version__, paths

log = logging.getLogger("cvora.bridge")
DEFAULT_PORT = 47821
MAX_BODY = 256 * 1024


def extension_ids() -> set[str]:
    ids = set()
    f = paths.app_dir() / "cvora" / "app" / "assets" / "extension_id.txt"
    for cand in (f, paths.app_dir() / "assets" / "extension_id.txt"):
        if cand.is_file():
            ids.add(cand.read_text(encoding="utf-8").strip())
    return ids


def new_token() -> str:
    return secrets.token_urlsafe(18)


class JobMessage(BaseModel):
    trigger: Literal["detected", "apply", "manual"]
    source: str = Field(default="generic", max_length=20)
    url: str = Field(default="", max_length=2000)
    title: str = Field(default="", max_length=300)
    company: str = Field(default="", max_length=300)
    location: str = Field(default="", max_length=300)
    employment_type: str = Field(default="", max_length=100)
    description: str = Field(default="", max_length=60000)
    adapter: str = Field(default="", max_length=40)
    adapter_version: str = Field(default="", max_length=20)


class _ExclusiveServer(ThreadingHTTPServer):
    """No SO_REUSEADDR; on Windows claim the port exclusively so no other
    process can bind 127.0.0.1:port alongside us and intercept requests."""
    allow_reuse_address = False

    def server_bind(self):
        import socket
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class BridgeServer:
    """Runs a ThreadingHTTPServer in a daemon thread. Callbacks run on the
    server thread; the Qt controller marshals them onto the UI thread."""

    def __init__(self, token_getter: Callable[[], str], on_job: Callable[[JobMessage], dict],
                 status_getter: Callable[[], dict], port: int = DEFAULT_PORT,
                 allowed_origins: set[str] | None = None):
        self.token_getter = token_getter
        self.on_job = on_job
        self.status_getter = status_getter
        self.port = port
        ids = allowed_origins if allowed_origins is not None else extension_ids()
        self.allowed = {f"chrome-extension://{i}" for i in ids}
        self.last_contact: float | None = None
        self.extension_version = ""
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.error: str | None = None

    # -------------------------------------------------------------- lifecycle
    def start(self) -> bool:
        server = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "CVora"
            sys_version = ""

            def log_message(self, fmt, *args):  # no request logging (URLs may be personal)
                pass

            def _reply(self, code: int, obj: dict | None = None):
                body = json.dumps(obj or {}).encode()
                self.send_response(code)
                origin = self.headers.get("Origin", "")
                if origin in server.allowed:
                    self.send_header("Access-Control-Allow-Origin", origin)
                    self.send_header("Vary", "Origin")
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                self._reply(405, {"error": "method not allowed"})

            def do_OPTIONS(self):
                origin = self.headers.get("Origin", "")
                if origin not in server.allowed:
                    return self._reply(403, {"error": "forbidden"})
                self.send_response(204)
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Methods", "POST")
                self.send_header("Access-Control-Allow-Headers", "Content-Type, X-CVora-Token")
                self.send_header("Access-Control-Max-Age", "600")
                self.end_headers()

            def do_POST(self):
                # Read the (size-capped) body first: replying before the client has
                # finished sending makes Windows reset the connection.
                try:
                    n = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    n = -1
                if n < 0 or n > MAX_BODY:
                    self.close_connection = True
                    return self._reply(413, {"error": "too large"})
                raw = self.rfile.read(n) if n else b""
                origin = self.headers.get("Origin", "")
                if origin not in server.allowed:
                    return self._reply(403, {"error": "forbidden"})
                token = self.headers.get("X-CVora-Token", "")
                expected = server.token_getter() or ""
                if not expected or not hmac.compare_digest(token.encode(), expected.encode()):
                    return self._reply(401, {"error": "not paired", "hint": "Copy the pairing code from CVora"})
                if (self.headers.get("Content-Type") or "").split(";")[0].strip() != "application/json":
                    return self._reply(415, {"error": "json only"})
                try:
                    data = json.loads(raw or b"{}")
                except json.JSONDecodeError:
                    return self._reply(400, {"error": "bad json"})
                import time
                server.last_contact = time.time()
                server.extension_version = str(self.headers.get("X-CVora-Extension", ""))[:20]
                path = self.path.split("?")[0]
                if path == "/v1/hello":
                    return self._reply(200, {"app": "CVora", "version": __version__, **server.status_getter()})
                if path == "/v1/status":
                    return self._reply(200, server.status_getter())
                if path == "/v1/job":
                    try:
                        msg = JobMessage.model_validate(data)
                    except ValidationError as e:
                        return self._reply(422, {"error": "invalid job", "detail": e.errors()[:3]})
                    try:
                        return self._reply(200, server.on_job(msg) or {"ok": True})
                    except Exception:
                        log.exception("job handler failed")
                        return self._reply(500, {"error": "internal"})
                return self._reply(404, {"error": "not found"})

        try:
            self._httpd = _ExclusiveServer(("127.0.0.1", self.port), Handler)
        except OSError as e:
            self.error = f"Port {self.port} is in use ({e.strerror}). Close the other program or change the port."
            log.error(self.error)
            return False
        self._httpd.daemon_threads = True
        self._thread = threading.Thread(target=self._httpd.serve_forever, name="cvora-bridge", daemon=True)
        self._thread.start()
        self.error = None
        return True

    def stop(self) -> None:
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None

    @property
    def running(self) -> bool:
        return self._httpd is not None
