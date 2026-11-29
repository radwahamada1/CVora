// CVora content helpers. Runs in the extension's isolated world: page scripts
// cannot read or call these functions.
(() => {
  if (window.__cvora && window.__cvora.common) return;
  const CV = (window.__cvora = window.__cvora || {});

  const clean = (s) => (s || "").replace(/ /g, " ").replace(/[ \t]+/g, " ").replace(/\n{3,}/g, "\n\n").trim();

  // innerText keeps list/paragraph line breaks, which the desktop analyzer relies on.
  const textOf = (el) => (el ? clean(el.innerText || el.textContent || "") : "");

  const first = (selectors, root = document) => {
    for (const sel of selectors) {
      try {
        const el = root.querySelector(sel);
        if (el && textOf(el)) return el;
      } catch (_) { /* invalid selector on this browser: skip */ }
    }
    return null;
  };

  function jsonLdJob() {
    const visit = (o) => {
      if (!o || typeof o !== "object") return null;
      if (Array.isArray(o)) { for (const x of o) { const r = visit(x); if (r) return r; } return null; }
      const t = o["@type"];
      if (t === "JobPosting" || (Array.isArray(t) && t.includes("JobPosting"))) return o;
      return o["@graph"] ? visit(o["@graph"]) : null;
    };
    for (const s of document.querySelectorAll('script[type="application/ld+json"]')) {
      try { const jp = visit(JSON.parse(s.textContent)); if (jp && jp.description) return jp; } catch (_) {}
    }
    return null;
  }

  function htmlToText(html) {
    // Parse in an inert document: nothing in it runs or loads.
    const doc = new DOMParser().parseFromString(`<div>${html}</div>`, "text/html");
    doc.querySelectorAll("li").forEach((li) => li.prepend("- "));
    doc.querySelectorAll("p,li,br,h1,h2,h3,h4,div").forEach((el) => el.append("\n"));
    return clean(doc.body.textContent);
  }

  function fromJsonLd(jp) {
    const org = jp.hiringOrganization || {};
    let loc = jp.jobLocation; if (Array.isArray(loc)) loc = loc[0];
    const a = (loc && loc.address) || {};
    const location = [a.addressLocality, a.addressRegion, a.addressCountry && (a.addressCountry.name || a.addressCountry)]
      .filter((x) => typeof x === "string" && x).join(", ") || (jp.jobLocationType === "TELECOMMUTE" ? "Remote" : "");
    return {
      title: clean(jp.title), company: clean(typeof org === "string" ? org : org.name),
      location, employment_type: [].concat(jp.employmentType || []).join(", "),
      description: htmlToText(jp.description),
    };
  }

  // Largest readable block near an "About the job"/"Job description" heading, else in <main>.
  function heuristicDescription() {
    const heads = [...document.querySelectorAll("h1,h2,h3,h4,strong,span")]
      .filter((h) => /^(about the job|job description|full job description|description|about the role)$/i.test(textOf(h)));
    for (const h of heads) {
      let el = h.parentElement;
      for (let i = 0; i < 5 && el; i++, el = el.parentElement) {
        const t = textOf(el);
        if (t.length > 400 && t.length < 30000) return t;
      }
    }
    const main = document.querySelector("main, [role=main], article") || document.body;
    let best = "", bestEl = null;
    main.querySelectorAll("section, article, div").forEach((el) => {
      const t = textOf(el);
      if (t.length > best.length && t.length < 30000 && el.querySelectorAll("a").length < 40) { best = t; bestEl = el; }
    });
    return best.length > 300 ? best : "";
  }

  function toast(message, kind = "info") {
    const id = "cvora-toast-host";
    document.getElementById(id)?.remove();
    const host = document.createElement("div");
    host.id = id;
    host.style.cssText = "position:fixed;right:20px;bottom:20px;z-index:2147483647;";
    const root = host.attachShadow({ mode: "closed" });
    const color = { info: "#8B7CF7", ok: "#7EE8C8", warn: "#F2C46D", error: "#F2727F" }[kind] || "#8B7CF7";
    root.innerHTML = `<style>
      .t{font:500 13px/1.4 Segoe UI,Inter,system-ui,sans-serif;color:#F4F3EF;background:#18181D;border:1px solid #3A3A46;
         border-left:3px solid ${color};border-radius:10px;padding:10px 14px;max-width:320px;box-shadow:0 6px 24px rgba(0,0,0,.35);
         display:flex;gap:10px;align-items:center}
      svg{flex:none}</style>
      <div class="t" role="status"><svg width="18" height="18" viewBox="0 0 100 100" aria-hidden="true">
      <path d="M55.36 31.96A21 21 0 1 0 53.37 69.97" stroke="#F4F3EF" stroke-width="10" fill="none" stroke-linecap="round"/>
      <path d="M53.37 69.97L75.17 28.33" stroke="#8B7CF7" stroke-width="10" fill="none" stroke-linecap="round"/></svg>
      <span></span></div>`;
    root.querySelector("span").textContent = message;
    document.documentElement.appendChild(host);
    setTimeout(() => host.remove(), 5000);
  }

  CV.common = { clean, textOf, first, jsonLdJob, fromJsonLd, heuristicDescription, htmlToText, toast };
})();
