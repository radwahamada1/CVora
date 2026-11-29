# CVora implementation tracker

Statuses: Not Started · In Progress · Implemented · Tested · Blocked.
"Tested" means verification evidence is listed beside it. Test suite: 78 tests, all passing (`pytest`, ≈80 s).

## Brand

| Feature | Status | Evidence | Known limitations |
|---|---|---|---|
| Logo concepts, approval (option 2 "Thread") | Tested | Approved by user 2026-11-29 | — |
| Refined mark, wordmark, lockups (SVG) | Implemented | `brand/svg/*` from `brand/build_brand.py` | SVGs checked via Pillow redraw, not in a browser renderer |
| App icons, .ico, tray icons, extension icons | Tested | Every .ico frame pixel-identical to its PNG; inspected at 16–256 px; extension icons render in Edge | — |
| Colour tokens + contrast | Tested | All semantic pairs ≥ AA (`brand/tokens/contrast-report.txt`) | — |
| Brand applied in app, orb, extension, popup | Tested | Screenshots of all dashboard pages, 9 orb states, popup | — |

## Core

| Feature | Status | Evidence | Known limitations |
|---|---|---|---|
| Job extraction + cleaning | Tested | JSON-LD, HTML, invisible-char removal, URL dedupe keys | — |
| Requirement analysis + AI grounding | Tested | Required/preferred/years/education; hallucinated requirements dropped | Heuristics tuned on fixtures |
| Explainable match score | Tested | Deterministic, sums, redistribution, synonyms, overlapping years | — |
| Fact gate | Tested | Blocks invented numbers, skills, names, role inflation, padding, foreign sources | Heuristic: subtle meaning shifts aren't detected |
| Tailoring, accept/reject, user edits | Tested | Chronology kept, no added skills, blocked→original, rejections restore, edits win with visible warnings | — |
| LaTeX render, escaping, compile, validation | Tested | Hostile text reads back literally; `--untrusted`; offline cache; name/sections/bullets verified in PDF | Latin script only; unprintable glyphs are reported, not silently dropped |
| Prompt-injection resistance | Tested | Hijacked-model test: nothing invented reaches the PDF | — |
| Resume import (PDF/DOCX/TXT) | Tested | Round-trip from generated PDF; DOCX lists; bad files; AI path masks contact details and drops ungrounded items | Unusual layouts (multi-column, tables) may need manual fixes |

## AI

| Feature | Status | Evidence | Known limitations |
|---|---|---|---|
| Offline provider | Tested | Used by every pipeline test | — |
| Anthropic provider (official SDK, structured output, refusal fallbacks, caching, cost) | Implemented | Real SDK against a local mock API: request shape, no contact details, errors, refusals | **No real Claude call made**: needs the user's API key |
| OpenAI-compatible provider | Not Started | — | Promised in PLAN.md; deferred |
| Consent before external AI | Tested | Controller test: needs_consent, no call made | Dialog itself not clicked in a test |
| Token/cost tracking, response cache | Tested | Usage rows; cached second run makes no AI call | Prices are a static table |

## Desktop

| Feature | Status | Evidence | Known limitations |
|---|---|---|---|
| Floating orb: frameless, translucent, topmost, 9 states | Tested | Real screen capture over live desktop at 150 % scaling; state sheet | — |
| Orb drag, click vs drag, saved position | Tested | Qt-level input test; position emitted and saved | Not driven with the physical mouse |
| Multi-monitor placement | Implemented | `clamp_rect` unit tests (left/top monitors, unplugged) | Only one physical display available |
| Idle cost | Tested | 0.0 s CPU over 20 s idle after a job; ~137 MB RAM | — |
| Dashboard pages (Home, Analysis, Editor, Preview, History, Master Resume, Settings) | Tested | Offscreen screenshots reviewed; UI tests for import, invalid save, reject+rebuild | — |
| Single instance, global hotkey, cancel | Tested | Real local socket handover; real RegisterHotKey + WM_HOTKEY; cancel test | — |
| Tray menu, notifications | Implemented | Built and shown in live runs | Menu actions not clicked in a test |
| Launch with Windows | Implemented | HKCU Run value written by installer task / settings | Not verified across a real sign-in |
| Secure API key storage | Tested | Credential Manager round trip in source and installed self-test | — |
| Delete all data | Tested | Rows, files, settings, logs removed; DB file contains no personal strings afterwards | — |

## Browser

| Feature | Status | Evidence | Known limitations |
|---|---|---|---|
| Local bridge (127.0.0.1, POST, Origin + token, exclusive port) | Tested | 10 security tests; port-hijack fix | — |
| Extension: detection, trusted Apply, SPA, dedupe, toast, popup, pairing | Tested | Headless Edge with real extension on realistic fixtures (8/8 repeat runs) | Edge only; **not run in Chrome** |
| LinkedIn / Indeed on the real sites | Blocked | Sites refused automated access (429 sign-in wall, Cloudflare) | **Needs a check in the user's own signed-in browser** |
| Generic sites (JSON-LD + heuristic, Scan this page) | Tested | JSON-LD extraction test | Popup scan button not clicked in a test (needs activeTab gesture) |
| Viewed jobs not stored | Tested | Controller and full E2E assert empty history before Apply | — |

## Delivery

| Feature | Status | Evidence | Known limitations |
|---|---|---|---|
| End-to-end: open job → Apply → PDF | Tested | Real app + real extension + trusted click → validated PDF, from source **and** from the installed exe | Fixture pages, not live sites |
| Frozen build + self-test | Tested | 8/8 checks in frozen build and installed copy, LaTeX with network fallback off | — |
| Installer (per-user) and uninstaller | Tested | Silent install to test folder; self-test; full E2E on installed exe; silent uninstall leaves no files, registry, shortcuts, data or credentials | Unsigned: SmartScreen warns. Interactive wizard pages not clicked |
| Docs | Implemented | `docs/USER_GUIDE.md`, `docs/DEVELOPMENT.md`, `docs/PLAN.md`, `THIRD_PARTY_NOTICES.md` | — |
| Signed installer, auto-update, store listings | Not Started | — | Future work |
| Arabic resumes / UI | Not Started | Architecture ready (Plex Arabic chosen); PDFs report unsupported glyphs | Future work |
