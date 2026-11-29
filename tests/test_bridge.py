import json
import socket
import urllib.error
import urllib.request

import pytest

from cvora.bridge import BridgeServer

EXT = "abcdefghijklmnopabcdefghijklmnop"
ORIGIN = f"chrome-extension://{EXT}"


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture
def bridge():
    received = []
    b = BridgeServer(token_getter=lambda: "tok-123", on_job=lambda m: received.append(m) or {"ok": True, "queued": True},
                     status_getter=lambda: {"state": "idle"}, port=_free_port(), allowed_origins={EXT})
    assert b.start()
    b.received = received
    yield b
    b.stop()


def call(b, path="/v1/job", body=None, origin=ORIGIN, token="tok-123", method="POST", ctype="application/json"):
    data = json.dumps(body if body is not None else {}).encode() if method == "POST" else None
    req = urllib.request.Request(f"http://127.0.0.1:{b.port}{path}", data=data, method=method)
    if origin:
        req.add_header("Origin", origin)
    if token:
        req.add_header("X-CVora-Token", token)
    if ctype and method == "POST":
        req.add_header("Content-Type", ctype)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


JOB = {"trigger": "apply", "source": "linkedin", "url": "https://www.linkedin.com/jobs/view/1/",
       "title": "Data Engineer", "company": "Fabrikam", "description": "Requirements: Python and SQL. " * 5}


def test_accepts_paired_extension(bridge):
    assert call(bridge, body=JOB) == (200, {"ok": True, "queued": True})
    assert bridge.received[0].title == "Data Engineer" and bridge.last_contact
    assert call(bridge, "/v1/hello")[1]["app"] == "CVora"


@pytest.mark.parametrize("kw,code", [
    ({"origin": None}, 403), ({"origin": "https://evil.example"}, 403),
    ({"origin": "chrome-extension://otherextensionidotherextensio"}, 403),
    ({"token": None}, 401), ({"token": "wrong"}, 401),
    ({"method": "GET"}, 405), ({"ctype": "text/plain"}, 415),
])
def test_rejects_everything_else(bridge, kw, code):
    assert call(bridge, body=JOB, **kw)[0] == code
    assert bridge.received == []


def test_validates_payload(bridge):
    assert call(bridge, body={"trigger": "launch-missiles"})[0] == 422
    assert call(bridge, body={**JOB, "title": "x" * 5000})[0] == 422
    assert call(bridge, "/v1/nope")[0] == 404


def test_port_in_use_reports_error():
    p = _free_port()
    a = BridgeServer(lambda: "t", lambda m: {}, lambda: {}, port=p, allowed_origins={EXT})
    b = BridgeServer(lambda: "t", lambda m: {}, lambda: {}, port=p, allowed_origins={EXT})
    assert a.start()
    try:
        assert not b.start() and "in use" in b.error
    finally:
        a.stop()
