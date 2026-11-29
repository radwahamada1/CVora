// Injected only when the user clicks "Scan this page" in the popup (activeTab).
(() => {
  const CV = window.__cvora;
  const adapter = CV.adapters.adapterFor(location.href);
  const job = CV.adapters.extract(adapter);
  if (job.description.length < 80) {
    CV.common.toast("CVora couldn't find a job description on this page. Copy it into CVora with Add a job.", "warn");
    return { ok: false, reason: "no_description" };
  }
  chrome.runtime.sendMessage({ type: "job", trigger: "manual", job }, (res) => {
    if (chrome.runtime.lastError) return;
    if (res && res.message) CV.common.toast(res.message, res.kind || "info");
  });
  return { ok: true, title: job.title, chars: job.description.length, adapter: job.adapter };
})();
