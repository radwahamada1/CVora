// Watches supported job sites for (1) a job being opened and (2) a real Apply
// click. It never clicks anything, never reads other tabs, and only sends the
// job on screen to the CVora desktop app on this computer.
(() => {
  if (window.__cvora && window.__cvora.detector) return;
  const CV = window.__cvora;
  const { adapterFor, extract, isApplyControl } = CV.adapters;
  const { toast } = CV.common;
  const adapter = adapterFor(location.href);
  if (!adapter) return;

  let lastKey = null;
  let waitObserver = null;
  const sentAt = new Map(); // `${key}|${trigger}` -> time, to avoid duplicates

  function currentKey() {
    try { return adapter.jobKey(new URL(location.href)); } catch (_) { return null; }
  }

  function send(trigger, job, key) {
    const tag = `${key}|${trigger}`;
    const now = Date.now();
    if (sentAt.has(tag) && now - sentAt.get(tag) < 30000) return;
    sentAt.set(tag, now);
    chrome.runtime.sendMessage({ type: "job", trigger, job }, (res) => {
      if (chrome.runtime.lastError || !res) return;
      if (trigger !== "detected" && res.message) toast(res.message, res.kind || "info");
    });
  }

  // Single-page sites change the URL before they swap in the new job, so a
  // fingerprint of what was on screen for the previous job tells us when the
  // new content has really arrived.
  let lastPrint = "";
  const fingerprint = (j) => `${j.title}|${j.description.slice(0, 300)}`;

  // Wait (briefly) until the new job's description has rendered, then report it once.
  function onJobChanged() {
    const key = currentKey();
    if (!key || key === lastKey) return;
    const previousPrint = lastKey ? lastPrint : null;
    lastKey = key;
    if (waitObserver) waitObserver.disconnect();
    const started = Date.now();
    const ready = () => {
      const j = extract(adapter);
      if (j.description.length < 120) return null;
      const fp = fingerprint(j);
      // same content as the previous job: still loading (accept after 4 s in case two jobs really match)
      if (previousPrint && fp === previousPrint && Date.now() - started < 4000) return null;
      return j;
    };
    const report = (j) => {
      if (currentKey() !== key) return;
      lastPrint = fingerprint(j);
      send("detected", j, key);
    };
    const now = ready();
    if (now) return report(now);
    waitObserver = new MutationObserver(() => {
      const j = ready();
      if (j) { waitObserver.disconnect(); waitObserver = null; report(j); }
      else if (Date.now() - started > 10000) { waitObserver.disconnect(); waitObserver = null; }
    });
    waitObserver.observe(document.body, { childList: true, subtree: true, characterData: true });
    // a quiet page produces no mutations: re-check once the 4 s grace period has passed
    setTimeout(() => { if (waitObserver) { const j = ready(); if (j) { waitObserver.disconnect(); waitObserver = null; report(j); } } }, 4100);
  }

  // Real user clicks only (isTrusted): a page script cannot fake an Apply.
  document.addEventListener("click", (e) => {
    if (!e.isTrusted || e.button !== 0) return;
    const target = e.target instanceof Element ? e.target : null;
    if (!target || !isApplyControl(adapter, target)) return;
    const key = currentKey() || `${adapter.name}:${location.pathname}`;
    const job = extract(adapter);
    if (job.description.length < 80) {
      toast("CVora couldn't read this job's description. Open the CVora popup and use Scan this page.", "warn");
      return;
    }
    send("apply", job, key);
  }, { capture: true, passive: true });

  // Single-page navigation: the Navigation API where available, plus a cheap URL check.
  if (window.navigation && navigation.addEventListener) {
    navigation.addEventListener("navigatesuccess", () => setTimeout(onJobChanged, 300));
  }
  let lastHref = location.href;
  setInterval(() => {
    if (location.href !== lastHref) { lastHref = location.href; onJobChanged(); }
  }, 1500);
  onJobChanged();
  CV.detector = true;
})();
