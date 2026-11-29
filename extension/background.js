// CVora service worker: the only part that talks to the desktop app, and only
// at http://127.0.0.1:47821 (this computer). Nothing is sent anywhere else.
const BASE = "http://127.0.0.1:47821";
const VERSION = chrome.runtime.getManifest().version;

async function token() {
  const { pairingToken } = await chrome.storage.local.get("pairingToken");
  return pairingToken || "";
}

async function call(path, body = {}) {
  const tok = await token();
  if (!tok) return { ok: false, error: "not_paired" };
  try {
    const r = await fetch(BASE + path, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CVora-Token": tok, "X-CVora-Extension": VERSION },
      body: JSON.stringify(body),
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
    });
    const data = await r.json().catch(() => ({}));
    if (r.status === 401) return { ok: false, error: "bad_token" };
    if (!r.ok) return { ok: false, error: data.error || `http_${r.status}` };
    return { ok: true, ...data };
  } catch (e) {
    return { ok: false, error: "app_not_running" };
  }
}

const MESSAGES = {
  queued: ["CVora is tailoring your resume for this job.", "info"],
  duplicate: ["You already have a tailored resume for this job. Open CVora to review it.", "ok"],
  busy: ["CVora is finishing another resume. Try again in a moment.", "warn"],
  needs_consent: ["Open CVora to allow AI processing for this resume.", "warn"],
  paused: ["Job detection is paused in CVora.", "warn"],
  noted: ["CVora saw this job. It makes a resume when you click Apply.", "info"],
  too_short: ["CVora couldn't read the job description on this page.", "warn"],
};
const ERRORS = {
  not_paired: "Open the CVora extension and paste your pairing code.",
  bad_token: "The pairing code changed. Paste the new code from CVora Settings.",
  app_not_running: "CVora isn't running. Start the CVora app and try again.",
};

function setBadge(text, color) {
  chrome.action.setBadgeText({ text });
  if (color) chrome.action.setBadgeBackgroundColor({ color });
}

// Poll briefly after a job is queued so the toolbar badge shows progress.
async function followProgress() {
  for (let i = 0; i < 60; i++) {
    await new Promise((r) => setTimeout(r, 2000));
    const s = await call("/v1/status");
    if (!s.ok) return setBadge("", null);
    if (s.state === "ready") return setBadge("✓", "#13785C");
    if (s.state === "error") return setBadge("!", "#B4232F");
    if (s.state === "idle") return setBadge("", null);
  }
  setBadge("", null);
}

chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  (async () => {
    if (msg.type === "job") {
      const j = msg.job || {};
      const res = await call("/v1/job", {
        trigger: msg.trigger, source: j.source, url: j.url, title: j.title, company: j.company,
        location: j.location, employment_type: j.employment_type, description: (j.description || "").slice(0, 60000),
        adapter: j.adapter, adapter_version: j.adapter_version,
      });
      if (!res.ok) return reply({ ok: false, message: ERRORS[res.error] || "CVora couldn't take this job.", kind: "error" });
      const [message, kind] = MESSAGES[res.action] || [res.message || "Sent to CVora.", "info"];
      if (res.action === "queued") { setBadge("…", "#5A49D6"); followProgress(); }
      return reply({ ok: true, action: res.action, message: res.message && res.action !== "queued" ? res.message : message, kind });
    }
    if (msg.type === "status") return reply(await call("/v1/status"));
    if (msg.type === "pair") {
      await chrome.storage.local.set({ pairingToken: (msg.token || "").trim() });
      const hello = await call("/v1/hello");
      if (!hello.ok && hello.error === "bad_token") await chrome.storage.local.remove("pairingToken");
      return reply(hello);
    }
    if (msg.type === "unpair") { await chrome.storage.local.remove("pairingToken"); return reply({ ok: true }); }
    reply({ ok: false });
  })();
  return true; // async reply
});
