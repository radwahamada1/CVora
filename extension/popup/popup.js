const $ = (id) => document.getElementById(id);
const send = (msg) => new Promise((res) => chrome.runtime.sendMessage(msg, (r) => res(r || { ok: false })));

const STATE = {
  idle: "Ready. Open a job and click Apply.", job_detected: "Job detected.", apply_detected: "Apply detected.",
  extracting: "Reading the job…", analyzing: "Analyzing requirements…", generating: "Tailoring your resume…",
  compiling: "Building the PDF…", ready: "Your resume is ready in CVora.", error: "Something went wrong. Open CVora.",
};

function setDot(kind) { $("dot").className = "dot " + (kind || ""); }

async function siteInfo() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  let label = "This site isn't automatically supported. You can still scan it.";
  try {
    const u = new URL(tab.url);
    if (/(^|\.)linkedin\.com$/.test(u.hostname)) label = "LinkedIn: jobs are detected when you click Apply.";
    else if (/(^|\.)indeed\.[a-z.]+$/.test(u.hostname)) label = "Indeed: jobs are detected when you click Apply.";
    if (!/^https?:$/.test(u.protocol)) { label = "Open a job posting to scan it."; $("scan").disabled = true; }
  } catch (_) { $("scan").disabled = true; }
  $("site").textContent = label;
  return tab;
}

async function refresh() {
  const s = await send({ type: "status" });
  $("pairing").hidden = true; $("page").hidden = true; $("unpair").hidden = true;
  if (s.ok) {
    setDot("ok");
    const paused = s.paused ? " Detection is paused." : "";
    $("status").textContent = (s.has_profile ? STATE[s.state] || s.state : "Set up your Master Resume in CVora first.") + paused;
    $("page").hidden = false; $("unpair").hidden = false;
    await siteInfo();
  } else if (s.error === "not_paired" || s.error === "bad_token") {
    setDot("warn");
    $("status").textContent = s.error === "bad_token" ? "The pairing code changed." : "Connect this browser to CVora.";
    $("pairing").hidden = false;
    $("code").focus();
  } else {
    setDot("err");
    $("status").textContent = "CVora isn't running. Start the CVora app, then reopen this popup.";
    $("unpair").hidden = false;
  }
}

$("connect").addEventListener("click", async () => {
  const code = $("code").value.trim();
  $("pairError").hidden = true;
  if (code.length < 10) { $("pairError").textContent = "Paste the full pairing code."; $("pairError").hidden = false; return; }
  $("connect").disabled = true;
  const r = await send({ type: "pair", token: code });
  $("connect").disabled = false;
  if (r.ok) { $("code").value = ""; return refresh(); }
  $("pairError").textContent = r.error === "bad_token" ? "That code isn't right. Copy it again from CVora."
    : "CVora isn't running. Start it and try again.";
  $("pairError").hidden = false;
});
$("code").addEventListener("keydown", (e) => { if (e.key === "Enter") $("connect").click(); });
$("code").addEventListener("input", () => { $("pairError").hidden = true; });

$("scan").addEventListener("click", async () => {
  const tab = await siteInfo();
  $("scan").disabled = true;
  $("scan").textContent = "Scanning…";
  try {
    const [res] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      files: ["content/common.js", "content/adapters.js", "content/scan.js"],
    });
    const r = res && res.result;
    $("status").textContent = r && r.ok ? `Sent “${r.title || "this job"}” to CVora.` : "No job description found on this page.";
  } catch (e) {
    $("status").textContent = "This page can't be scanned (browser pages and the web store are off limits).";
  }
  $("scan").textContent = "Scan this page";
  $("scan").disabled = false;
});

$("unpair").addEventListener("click", async () => { await send({ type: "unpair" }); refresh(); });
refresh();
