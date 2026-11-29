# CVora implementation tracker

Statuses: Not Started · In Progress · Implemented · Tested · Blocked.
"Tested" only where test evidence exists. Suite: **79 tests, all passing** (`pytest`, ≈85 s).

| Feature | Status | Implementation evidence | Test results | Known limitations | Remaining work |
|---|---|---|---|---|---|
| Logo + brand identity | Tested | `brand/` (generator, SVG, PNG, ICO, tokens) | Approved by user; .ico frames pixel-identical; contrast ≥ AA | SVGs not viewed in a browser renderer | — |
| Job extraction + cleaning | Tested | `core/extract.py` | JSON-LD, HTML, hidden-char removal, URL dedupe | — | — |
| Requirement analysis + AI grounding | Tested | `core/analyze.py` | Required/preferred/years/education; ungrounded AI items dropped | Tuned on fixtures | Tune on real postings |
| Explainable match score | Tested | `core/scoring.py` | Deterministic, sums, redistribution, synonyms | — | — |
| Fact gate | Tested | `core/factcheck.py` | Blocks invented numbers/skills/names, role inflation, padding | Can't judge subtle meaning shifts | — |
| Tailoring, accept/reject, user edits | Tested | `core/tailor.py`, Resume editor | Chronology, no added skills, rejections restore, edits flagged | — | — |
| LaTeX render, escaping, compile, validation | Tested | `latex/` | Hostile text literal; `--untrusted`; offline cache; glyph loss reported | Latin script only; one template | More templates; Arabic font |
| Prompt-injection resistance | Tested | prompts + grounding + fact gate | Hijacked-model test: nothing invented reaches the PDF | — | — |
| Resume import (PDF/DOCX/TXT) | Tested | `core/importer.py`, Import button | Round-trip PDF, DOCX lists, bad files; AI path masks contact details | Multi-column/table layouts need manual fixes | — |
| Offline AI provider | Tested | `ai/fake.py` | Used by all pipeline tests | — | — |
| Anthropic provider | Implemented | `ai/anthropic_provider.py` (official SDK) | Real SDK vs local mock API: request shape, no contact/name/links, errors, refusals | **No real Claude call yet**; cancel can't interrupt an in-flight request | One real run with your key |
| OpenAI-compatible provider | Not Started | — | — | Promised in plan; deferred | Add adapter |
| Consent, token/cost tracking, AI cache | Tested | controller, `storage/db.py` | needs_consent path; usage rows; cached rerun makes no call | Consent dialog not clicked; static price table | — |
| AI failure visibility | Tested | `notes_json`, editor summary | Failed tailoring falls back offline and is recorded | — | — |
| Floating orb (9 states, transparency, topmost) | Tested | `app/orb.py` | Real screen capture at 150 % scaling; state sheet; idle CPU 0.0 s/20 s | — | — |
| Orb drag / click | Tested | `app/orb.py` | Qt-level input: drag emits position, jitter still clicks | Physical mouse not used | — |
| Orb saved position + multi-monitor | Implemented | settings `orb_pos`, `clamp_rect` | `clamp_rect` unit tests | Save→restart→restore not run; one display only | Check on a 2-monitor setup |
| Dashboard pages | Tested | `app/pages/` | Screenshots reviewed (6 of 7 pages); UI tests: import, invalid save, reject+rebuild | History page not viewed in a screenshot | — |
| Single instance, global hotkey | Tested | `app/main.py` | Real socket handover; real RegisterHotKey + WM_HOTKEY | — | — |
| Cancel | Tested | controller/pipeline | Offline cancel lands at next checkpoint | Not tested with a real AI call | — |
| Tray menu, notifications | Implemented | `app/main.py` | Shown in live runs | Menu items not clicked in a test | — |
| Launch with Windows | Implemented | installer task (opt-in), Settings | Run value set/removed by installer | Not verified across a real sign-in | — |
| API key storage | Tested | `secrets_store.py` | Credential Manager round trip (source + installed) | — | — |
| Delete all data | Tested | `Store.delete_everything` | No personal strings left in DB file; files, settings, logs cleared | — | — |
| Local bridge | Tested | `bridge.py` | 10 security tests (Origin, token, method, size, exclusive port) | — | — |
| Extension: detection, trusted Apply, SPA, dedupe, toast | Tested | `extension/` | Headless Edge, realistic fixtures, 8/8 repeat runs | Edge only | Run in Chrome |
| Extension pairing popup | Implemented | `extension/popup/` | Popup renders "Ready" when paired; refuses wrong token | Connect button not clicked in a test | — |
| LinkedIn / Indeed live sites | Blocked | adapters with signed-in + guest selectors, JSON-LD, heuristic | Sites refused automated access (429 sign-in wall, Cloudflare) | Unverified on live pages | **Your check in your signed-in browser** |
| Viewed jobs not stored | Tested | controller | History empty until Apply (unit + full E2E) | — | — |
| End-to-end: open job → Apply → PDF | Tested | whole product | Real app + real extension + trusted click → validated PDF, from source and from the installed exe | Fixture pages | — |
| Frozen build + self-test | Tested | `packaging/`, `--selftest` | 8/8 checks in build and installed copy, LaTeX network off | — | — |
| Installer / uninstaller | Tested | `packaging/cvora.iss` | Silent install, self-test, E2E, clean uninstall (no files, registry, shortcuts, data, credentials) | Unsigned (SmartScreen warns); wizard pages not clicked | Code signing |
| Docs | Implemented | `docs/`, `README.md`, `THIRD_PARTY_NOTICES.md` | — | — | — |
| Auto-update, store listings, Arabic UI | Not Started | — | — | — | Future |
