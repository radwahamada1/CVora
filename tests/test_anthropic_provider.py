"""Exercises the real Anthropic SDK against a local mock of the Messages API:
verifies the request CVora sends and how responses and errors are handled."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

anthropic = pytest.importorskip("anthropic")

from cvora.ai.anthropic_provider import AnthropicProvider, estimate_cost  # noqa: E402
from cvora.ai.base import AIError, CallOptions  # noqa: E402
from cvora.ai import tasks  # noqa: E402
from cvora.core.analyze import analyze  # noqa: E402
from cvora.core.models import JobAnalysis, TailorDraft  # noqa: E402
from cvora.core.scoring import score  # noqa: E402


class Mock:
    def __init__(self):
        self.requests = []
        self.replies = []      # list of (status, body dict)

        mock = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                n = int(self.headers.get("Content-Length", 0))
                mock.requests.append({"path": self.path, "headers": dict(self.headers), "body": json.loads(self.rfile.read(n))})
                status, body = mock.replies.pop(0)
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def message(self, obj, stop="end_turn", model="claude-opus-5-5"):
        return 200, {"id": "msg_1", "type": "message", "role": "assistant", "model": model,
                     "content": [{"type": "text", "text": json.dumps(obj)}], "stop_reason": stop, "stop_sequence": None,
                     "usage": {"input_tokens": 1200, "output_tokens": 300, "cache_read_input_tokens": 0,
                               "cache_creation_input_tokens": 1000}}


@pytest.fixture
def mock():
    m = Mock()
    yield m
    m.httpd.shutdown()


@pytest.fixture
def provider(mock):
    client = anthropic.Anthropic(api_key="sk-ant-test-0000000000000000", base_url=mock.url, max_retries=0)
    return AnthropicProvider(api_key="unused", model="claude-opus-5-5", client=client)


ANALYSIS = {"requirements": [{"text": "Python", "kind": "skill", "importance": "required", "quote": "Strong Python and SQL."},
                             {"text": "Kafka", "kind": "skill", "importance": "preferred", "quote": "Kafka streaming experience."}],
            "responsibilities": ["Design and run batch and streaming pipelines."], "min_years": 5, "seniority": "senior",
            "employment_type": "full-time", "keywords": ["Airflow"]}


def test_analysis_request_shape_and_parsing(mock, provider, linkedin_posting):
    mock.replies.append(mock.message(ANALYSIS))
    out, notes = tasks.analyze_job(provider, linkedin_posting)
    req = mock.requests[0]
    body, headers = req["body"], {k.lower(): v for k, v in req["headers"].items()}
    assert req["path"].startswith("/v1/messages")
    assert "server-side-fallback-2026-07-01" in headers.get("anthropic-beta", "")
    assert body["fallbacks"] == "default" and body["model"] == "claude-opus-5-5"
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert body["cache_control"] == {"type": "ephemeral"}
    assert "<job_posting>" in body["messages"][0]["content"][0]["text"]
    assert [r.text for r in out.requirements] == ["Python", "Kafka"] and out.min_years == 5 and out.provider == "anthropic"


def test_tailor_sends_no_contact_details_and_splits_profile_block(mock, provider, profile, linkedin_posting):
    a = analyze(linkedin_posting)
    draft = {"summary": {"text": "Data engineer who builds reliable batch and streaming pipelines.", "source_ids": ["summary"],
                         "reason": "keeps your words"},
             "skill_order": ["sk8", "sk1"], "skill_labels": [{"skill_id": "sk8", "label": "Kubernetes"}],
             "experience": [{"id": "e1", "include": True, "bullets": [{"text": "Deployed pipeline services on Kubernetes with Docker, reducing failed runs by 35%.",
                                                                      "source_ids": ["e1b3"], "reason": "job asks for Kubernetes"}]}],
             "projects": []}
    mock.replies.append(mock.message(draft))
    out = tasks.tailor(provider, profile, linkedin_posting, a, score(profile, a))
    body = mock.requests[0]["body"]
    blocks = body["messages"][0]["content"]
    sent = json.dumps(body)
    assert len(blocks) == 2 and blocks[0]["text"].startswith("<profile>") and blocks[0]["text"].endswith("</profile>")
    for private in ("maya.haddad@example.com", "+1 555 0100", "Maya Haddad", "maya-example"):
        assert private not in sent, private
    assert isinstance(out, TailorDraft) and out.skill_labels == {"sk8": "Kubernetes"} and out.provider == "anthropic"


def test_refusal_and_truncation_become_plain_errors(mock, provider, linkedin_posting):
    mock.replies.append(mock.message(ANALYSIS, stop="refusal"))
    with pytest.raises(AIError, match="declined"):
        provider.generate("analyze_job", "s", "u", JobAnalysis, CallOptions())
    mock.replies.append(mock.message(ANALYSIS, stop="max_tokens"))
    with pytest.raises(AIError, match="cut off"):
        provider.generate("analyze_job", "s", "u", JobAnalysis, CallOptions())


@pytest.mark.parametrize("status,needle", [(401, "rejected"), (404, "isn't available"), (429, "rate-limiting"),
                                           (400, "rejected the request"), (529, "provider error")])
def test_http_errors_map_to_messages(mock, provider, status, needle):
    mock.replies.append((status, {"type": "error", "error": {"type": "x", "message": "nope"}}))
    with pytest.raises(AIError, match=needle):
        provider.generate("analyze_job", "s", "u", JobAnalysis, CallOptions(max_retries=0))


def test_failed_ai_analysis_falls_back_to_builtin(mock, provider, linkedin_posting):
    mock.replies.append((401, {"type": "error", "error": {"type": "authentication_error", "message": "bad key"}}))
    out, notes = tasks.analyze_job(provider, linkedin_posting, CallOptions(max_retries=0))
    assert out.provider == "heuristic" and any("unavailable" in n for n in notes)


def test_cost_estimate():
    class U:
        input_tokens, output_tokens, cache_read_input_tokens, cache_creation_input_tokens = 1_000_000, 100_000, 0, 0
    assert estimate_cost("claude-opus-5-5", U) == 6.0
    assert estimate_cost("claude-haiku-5-5", U) == 0.15


def test_ai_import_masks_contact_and_drops_invented(mock, provider):
    text = ("Lina Farah\nProduct Analyst | Beirut, Lebanon\nlina@example.com | +961 70 000 000 | linkedin.com/in/lina-example\n"
            "Experience\nProduct Analyst | Contoso | Beirut\nJan 2022 - Present\n- Ran A/B tests on checkout flow\n"
            "Skills\nSQL, Python, Amplitude\nEducation\nAUB, BSc, Economics\n2014 - 2018\n")
    ai = {"full_name": "Lina Farah", "headline": "Product Analyst", "location": "Beirut, Lebanon", "summary": "",
          "skills": [{"skill_id": "Tools", "label": "SQL"}, {"skill_id": "Tools", "label": "Tableau"}],
          "experience": [{"title": "Product Analyst", "organization": "Contoso", "location": "Beirut", "start": "Jan 2022",
                          "end": "Present", "points": ["Ran A/B tests on checkout flow", "Grew revenue 40% single-handedly"],
                          "tools": []}],
          "projects": [], "education": [], "certifications": [], "achievements": [], "languages": []}
    mock.replies.append(mock.message(ai))
    prof, notes = tasks.import_profile(provider, text)
    sent = json.dumps(mock.requests[0]["body"])
    assert "lina@example.com" not in sent and "+961" not in sent and "lina-example" not in sent
    assert "2014 - 2018" in sent                               # year ranges are not mistaken for phone numbers
    assert prof.personal.email == "lina@example.com"          # filled in locally
    assert [s.name for s in prof.skills] == ["SQL"]           # Tableau not in the file
    assert [b.text for b in prof.experience[0].bullets] == ["Ran A/B tests on checkout flow"]
    assert prof.experience[0].start == "2022-01" and prof.experience[0].end is None
    assert any("Left out" in n for n in notes)
