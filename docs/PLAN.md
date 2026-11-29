# CVora implementation plan

## Environment (inspected 2026-11-29)

- Windows 10 Pro, one active display at 1707×960 (display scaling on), Chrome and Edge installed.
- Toolchains: Python 3.12 and git only. No Node, .NET, Rust or LaTeX.
- Already installed: pydantic, httpx, pypdf, pdfplumber, pypdfium2, openai.
- **C: has 4.4 GB free.** The venv, caches, build temp and the LaTeX cache all go on F:.
- No AI API key present.

## Stack

| Part | Choice | Why |
|---|---|---|
| Desktop app | Python 3.12 + **PySide6 (Qt 6)** | Native frameless, translucent, topmost windows, tray and multi-monitor APIs; low idle CPU; no new toolchain needed |
| PDF preview | **pypdfium2** (already installed), pages rendered into Qt | Avoids the 40 MB Qt add-ons package |
| LaTeX | **Tectonic** (single exe, no shell escape, cache can be pre-seeded) | Avoids a multi-GB MiKTeX or TeX Live install |
| Browser | **Plain-JS Manifest V3 extension** for Chrome and Edge | No build step. Site adapters for LinkedIn and Indeed, plus a generic JSON-LD `JobPosting` fallback |
| Extension ↔ app | HTTP on **127.0.0.1** only, pairing token, Origin locked to the extension ID (fixed `key` in the manifest) | Works when the app is running; refuses anything else |
| Storage | SQLite + versioned files in `%LOCALAPPDATA%\CVora`; API keys in **Windows Credential Manager** (keyring) | Local-first; no secrets on disk |
| AI | Provider adapters (Anthropic by default, plus OpenAI-compatible) over httpx; a fake provider for tests | Structured JSON validated with pydantic; retries, timeouts, cancellation, token and cost tracking, response cache |
| Packaging | **PyInstaller** + **Inno Setup** | Per-user installer, Start-menu entry, optional "launch with Windows", clean uninstall |

## Design principles

- **The AI proposes and code decides.** The LLM extracts requirements and drafts rewrites. Deterministic code does the scoring, LaTeX rendering, escaping and validation.
- **Fact gate.** Every tailored bullet must cite source IDs from the Master Profile. A verifier rejects any new skill, employer, date, metric or certification not found in the cited sources. Rejected changes never reach the PDF.
- **Explainable match score:** required skills covered 60%, preferred 20%, experience 10%, education and certifications 10%. Every point is linked to evidence. It is never "LLM confidence".
- **Job text is untrusted.** It's delimited and the instructions are stripped, it can't set tools or templates, and the output schema is fixed.
- **No AI-written LaTeX.** Validated data goes through an escaping renderer into a fixed template. Tectonic runs in a temp dir with a timeout and no shell escape.
- **Consent.** Before anything leaves the machine for the first time, CVora shows exactly what would be sent and to whom.

## Order of work

0. **Spikes** to validate the risky assumptions: Orb window at 1707×960 with scaling; Tectonic compile, online then offline; extension → localhost with token and Origin checks; package the empty shell with PyInstaller.
1. **Core slice without UI:** schemas → fixture job page → extraction → deterministic match → fake-AI tailoring → fact gate → LaTeX → PDF → validation. Tested end to end.
2. **Desktop:** Orb (9 states), tray, dashboard (Home, Job analysis, Resume editor, Preview, History, Settings), onboarding.
3. **Browser:** extension with LinkedIn and Indeed adapters, Apply detection, SPA navigation, dedupe, manual "Scan this page".
4. **Real AI providers:** consent screen, cost display, caching.
5. **Master Resume import** (PDF, DOCX, TXT) with review; accept or reject each change; version history.
6. **Production readiness:** installer, startup, diagnostics and logs (with sensitive data scrubbed), data deletion, docs, full test pass.

## Known limits (stated up front)

- **Extension install:** neither Chrome nor Edge lets a regular Windows user silently install an extension that isn't in their store. The first version uses a guided one-time "Load unpacked" step. A store listing is future work.
- **Unsigned installer:** Windows SmartScreen will warn until the installer is code-signed.
- **LinkedIn and Indeed** change their pages often. Adapters are built from page structure captured now and tested against saved fixtures, and manual scan remains the fallback. CVora never signs in, never gets past bot checks, and never submits applications.
- **Multi-monitor:** only one display is attached here. Placement logic is unit-tested, and real multi-screen checks are left for you.
- **Real AI calls** need your API key, entered in Settings. Until then, AI rows are tested with the fake provider only.
- **Tectonic** downloads the TeX packages it needs on its first compile. The installer will ship a pre-seeded cache so that end users can work offline.

## Deviations from this plan (as delivered)

- **OpenAI-compatible provider:** not built. Only Anthropic Claude (official SDK) and the offline provider exist.
  The provider interface (`cvora/ai/base.py`) is ready for another adapter.
- **JetBrains Mono:** listed in the brand tokens but not bundled; the app shows no code, so no monospace font ships.
- **Extension testing:** automated tests run in Edge (Chrome 137+ no longer allows loading unpacked extensions from
  the command line). Chrome itself has not run the extension yet.
- **Live sites:** LinkedIn and Indeed blocked automated access, so site adapters are verified on realistic fixtures
  only. A check in the user's own signed-in browser is the remaining step.
