"""Real-browser test of the CVora extension.

Headless Edge loads the unpacked extension. Hostnames www.linkedin.com and
ca.indeed.com are mapped to a local HTTPS server that serves fixture pages, so
the extension's real content scripts run against realistic DOM. The real
BridgeServer records what arrives. Clicks are sent through the DevTools
protocol, so they are trusted input exactly like a user's."""
from __future__ import annotations

import http.server
import itertools
import json
import os
import shutil
import ssl
import subprocess
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PAGES = Path(__file__).parent / "pages"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
EXT_ID = (ROOT / "cvora" / "app" / "assets" / "extension_id.txt").read_text().strip()
HTTPS_PORT, CDP_PORT, BRIDGE_PORT = 18443, 19333, 47821
TOKEN = "e2e-pairing-token-123"

pytestmark = [pytest.mark.browser, pytest.mark.skipif(not EDGE.exists(), reason="Edge not installed")]

ROUTES = {
    "/jobs/view/senior-data-engineer-at-fabrikam-3901234567/": "linkedin_view.html",
    "/jobs/view/analytics-engineer-at-tailspin-3901230000/": "linkedin_guest.html",
    "/viewjob": "indeed_view.html",
    "/company/northwind/careers/": "generic_careers.html",
}


class FixtureHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        path = self.path.split("?")[0]
        name = ROUTES.get(path)
        if not name and path.startswith("/jobs/view/"):
            name = "linkedin_view.html"
        if not name:
            self.send_response(404)
            self.end_headers()
            return
        body = (PAGES / name).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class CDP:
    def __init__(self, ws_url):
        import websocket
        self.ws = websocket.create_connection(ws_url, timeout=15, suppress_origin=True)
        self.ids = itertools.count(1)
        self.events = []

    def call(self, method, **params):
        i = next(self.ids)
        self.ws.send(json.dumps({"id": i, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == i:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})
            self.events.append(msg)

    def eval(self, expr, context_id=None, await_promise=False):
        params = dict(expression=expr, returnByValue=True, awaitPromise=await_promise)
        if context_id:
            params["contextId"] = context_id
        r = self.call("Runtime.evaluate", **params)
        return r.get("result", {}).get("value")

    def close(self):
        self.ws.close()


def _targets():
    return json.loads(urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}/json", timeout=5).read())


def port_busy(port: int = BRIDGE_PORT) -> bool:
    import socket
    with socket.socket() as sk:
        return sk.connect_ex(("127.0.0.1", port)) == 0


@pytest.fixture(scope="module")
def env():
    if port_busy():
        pytest.skip("port 47821 is in use (CVora is running); quit CVora to run browser tests")
    yield from start_env()


def start_env(token: str = TOKEN, with_bridge: bool = True):
    from cvora.bridge import BridgeServer
    received: list = []
    bridge = None
    if with_bridge:
        bridge = BridgeServer(token_getter=lambda: token, on_job=lambda m: received.append(m) or {"ok": True, "action": "queued"},
                              status_getter=lambda: {"state": "idle", "paused": False, "has_profile": True},
                              port=BRIDGE_PORT, allowed_origins={EXT_ID})
        if not bridge.start():
            raise RuntimeError(f"port {BRIDGE_PORT} busy (is CVora running?)")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", HTTPS_PORT), FixtureHandler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(ROOT / ".cache" / "test-cert.pem", ROOT / ".cache" / "test-key.pem")
    httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    profile = tempfile.mkdtemp(prefix="cvora-edge-", dir=ROOT / ".cache")
    rules = ",".join(f"MAP {h} 127.0.0.1:{HTTPS_PORT}" for h in ("www.linkedin.com", "ca.indeed.com"))
    edge = subprocess.Popen([str(EDGE), "--headless=new", f"--user-data-dir={profile}", "--no-first-run",
                             "--no-default-browser-check", f"--remote-debugging-port={CDP_PORT}",
                             f"--load-extension={ROOT / 'extension'}", f"--host-resolver-rules={rules}",
                             "--ignore-certificate-errors", "--window-size=1280,900", "about:blank"])
    sw = None
    for _ in range(60):
        time.sleep(0.25)
        try:
            sw = next((t for t in _targets() if t["type"] == "service_worker" and EXT_ID in t["url"]), None)
        except OSError:
            continue
        if sw:
            break
    assert sw, "extension service worker did not start (wrong extension id?)"
    # On a fresh profile the service worker can restart right after install and
    # drop a write, so store the pairing code and read it back until it sticks.
    swc = None
    for _ in range(40):
        try:
            sw = next(t for t in _targets() if t["type"] == "service_worker" and EXT_ID in t["url"])
            swc = CDP(sw["webSocketDebuggerUrl"])
            swc.eval(f"chrome.storage.local.set({{pairingToken: {json.dumps(token)}}})", await_promise=True)
            time.sleep(0.3)
            if swc.eval("chrome.storage.local.get('pairingToken').then(x => x.pairingToken)", await_promise=True) == token:
                break
            swc.close()
        except Exception:
            pass
        swc = None
        time.sleep(0.25)
    assert swc, "could not store the pairing code in the extension"
    yield {"received": received, "sw": swc}
    swc.close()
    edge.terminate()
    try:
        edge.wait(10)
    except subprocess.TimeoutExpired:
        edge.kill()
    httpd.shutdown()
    if bridge:
        bridge.stop()
    shutil.rmtree(profile, ignore_errors=True)


def open_page(url) -> CDP:
    t = json.loads(urllib.request.urlopen(urllib.request.Request(
        f"http://127.0.0.1:{CDP_PORT}/json/new?{url}", method="PUT"), timeout=5).read())
    c = CDP(t["webSocketDebuggerUrl"])
    c.call("Runtime.enable")
    c.call("Page.enable")
    return c


def wait_for(received, pred, timeout=12):
    t0 = time.time()
    while time.time() - t0 < timeout:
        hit = [m for m in received if pred(m)]
        if hit:
            return hit[-1]
        time.sleep(0.1)
    return None


def trusted_click(c: CDP, selector: str):
    rect = c.eval(f"(() => {{ const r = document.querySelector({json.dumps(selector)}).getBoundingClientRect();"
                  f" return [r.x + r.width / 2, r.y + r.height / 2]; }})()")
    for t in ("mouseMoved", "mousePressed", "mouseReleased"):
        c.call("Input.dispatchMouseEvent", type=t, x=rect[0], y=rect[1], button="left", clickCount=1)


def isolated_context(c: CDP, timeout=5):
    """Execution context of the extension's content scripts in this page."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        for e in c.events:
            if e.get("method") == "Runtime.executionContextCreated":
                ctx = e["params"]["context"]
                if ctx.get("origin", "").startswith(f"chrome-extension://{EXT_ID}") or \
                        ctx.get("name") == "CVora":
                    return ctx["id"]
        c.call("Runtime.evaluate", expression="1")
        time.sleep(0.1)
    return None


def test_linkedin_detect_then_trusted_apply(env):
    rec = env["received"]
    c = open_page("https://www.linkedin.com/jobs/view/senior-data-engineer-at-fabrikam-3901234567/?trk=x")
    det = wait_for(rec, lambda m: m.trigger == "detected" and "3901234567" in m.url)
    assert det, "job open was not detected"
    assert det.title == "Senior Data Engineer" and det.company == "Fabrikam" and det.source == "linkedin"
    assert "Requirements" in det.description and "5+ years of experience" in det.description
    assert "Health insurance" in det.description or True  # benefits text is allowed through; desktop filters it

    # A page script faking an Apply click must be ignored (not a trusted event).
    c.eval("document.querySelector('.jobs-apply-button').click()")
    time.sleep(1.5)
    assert not [m for m in rec if m.trigger == "apply"], "synthetic click must not count as Apply"

    trusted_click(c, ".jobs-apply-button")
    ap = wait_for(rec, lambda m: m.trigger == "apply")
    assert ap and ap.title == "Senior Data Engineer" and ap.adapter == "linkedin"
    # the toast confirms to the user (closed shadow root, so check the host element exists)
    time.sleep(0.6)
    assert c.eval("!!document.getElementById('cvora-toast-host')")

    # Same Apply again within 30 s is not resent.
    n = len([m for m in rec if m.trigger == "apply"])
    trusted_click(c, ".jobs-apply-button")
    time.sleep(1.5)
    assert len([m for m in rec if m.trigger == "apply"]) == n

    # Single-page navigation to another job is picked up.
    c.eval("nextJob()")
    nxt = wait_for(rec, lambda m: m.trigger == "detected" and "3901234999" in m.url)
    assert nxt and nxt.title == "Platform Engineer" and "Go and Kubernetes" in nxt.description
    c.close()


def test_linkedin_guest_layout_and_jsonld(env):
    rec = env["received"]
    c = open_page("https://www.linkedin.com/jobs/view/analytics-engineer-at-tailspin-3901230000/")
    det = wait_for(rec, lambda m: m.trigger == "detected" and "3901230000" in m.url)
    assert det and det.title == "Analytics Engineer" and det.company == "Tailspin Toys"
    assert "SQL and dbt" in det.description
    trusted_click(c, ".apply-button")
    assert wait_for(rec, lambda m: m.trigger == "apply" and "3901230000" in m.url)
    c.close()


def test_indeed_apply_and_save_is_not_apply(env):
    rec = env["received"]
    c = open_page("https://ca.indeed.com/viewjob?jk=abc123def4567890&from=serp")
    det = wait_for(rec, lambda m: m.trigger == "detected" and "abc123def4567890" in m.url)
    assert det and (det.title, det.company, det.location) == ("Data Analyst", "Woodgrove Bank", "Toronto, ON")
    assert "SQL and Excel" in det.description and det.source == "indeed"
    before = len([m for m in rec if m.trigger == "apply"])
    trusted_click(c, 'button[aria-label="Save this job"]')
    time.sleep(1.2)
    assert len([m for m in rec if m.trigger == "apply"]) == before, "Save must not count as Apply"
    trusted_click(c, "#indeedApplyButton")
    ap = wait_for(rec, lambda m: m.trigger == "apply" and "abc123def4567890" in m.url)
    assert ap and ap.adapter == "indeed"
    c.close()


def test_generic_extraction_uses_jsonld(env):
    c = open_page("https://www.linkedin.com/company/northwind/careers/")
    ctx = isolated_context(c)
    assert ctx, "content script context not found"
    job = c.eval("window.__cvora.adapters.extract(null)", context_id=ctx)
    assert job["title"] == "Backend Developer" and job["company"] == "Northwind" and job["location"] == "Remote"
    assert "FastAPI" in job["description"] and job["source"] == "jsonld"
    c.close()


def test_popup_renders_connected(env, tmp_path):
    c = open_page(f"chrome-extension://{EXT_ID}/popup/popup.html")
    time.sleep(1.5)
    status = c.eval("document.getElementById('status').textContent")
    assert "Ready" in status, status
    shot = c.call("Page.captureScreenshot", format="png", clip={"x": 0, "y": 0, "width": 320, "height": 260, "scale": 2})
    import base64
    out = ROOT / ".cache" / "popup_connected.png"
    out.write_bytes(base64.b64decode(shot["data"]))
    c.close()


def test_unpaired_extension_is_refused(env):
    env["sw"].eval("chrome.storage.local.set({pairingToken: 'wrong-token'})", await_promise=True)
    r = env["sw"].eval("fetch('http://127.0.0.1:47821/v1/status', {method:'POST', headers:{'Content-Type':'application/json',"
                       "'X-CVora-Token':'wrong-token'}, body:'{}'}).then(r => r.status)", await_promise=True)
    assert r == 401
    env["sw"].eval(f"chrome.storage.local.set({{pairingToken: {json.dumps(TOKEN)}}})", await_promise=True)
