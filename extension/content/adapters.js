// Site adapters. Each lists ranked selectors for the signed-in and the guest
// layout of a site; extraction falls back to schema.org JSON-LD and then to a
// text heuristic. Selectors are data, so they can be updated without touching
// the detection logic.
(() => {
  if (window.__cvora && window.__cvora.adapters) return;
  const CV = window.__cvora;
  const { first, textOf, jsonLdJob, fromJsonLd, heuristicDescription, clean } = CV.common;

  const APPLY_TEXT = /^(easy\s+apply|apply|apply now|apply on company (site|website)|i'?m interested|continue to apply)$/i;
  const NOT_APPLY = /\b(applied|save|saved|share|alert|unfollow)\b/i;

  const linkedin = {
    name: "linkedin",
    version: "1",
    match: (u) => /(^|\.)linkedin\.com$/.test(u.hostname),
    jobKey(u) {
      const m = u.pathname.match(/\/jobs\/view\/(?:[^/]*-)?(\d{6,})/) || u.search.match(/[?&]currentJobId=(\d{6,})/);
      return m ? `linkedin:${m[1]}` : null;
    },
    fields: {
      title: [".job-details-jobs-unified-top-card__job-title h1", ".job-details-jobs-unified-top-card__job-title",
              ".jobs-unified-top-card__job-title", "h1.top-card-layout__title", ".topcard__title", "main h1"],
      company: [".job-details-jobs-unified-top-card__company-name a", ".job-details-jobs-unified-top-card__company-name",
                ".jobs-unified-top-card__company-name", "a.topcard__org-name-link", ".topcard__flavor a"],
      location: [".job-details-jobs-unified-top-card__primary-description-container .tvm__text",
                 ".job-details-jobs-unified-top-card__bullet", ".jobs-unified-top-card__bullet",
                 ".topcard__flavor--bullet"],
      description: ["#job-details", ".jobs-description__content .jobs-box__html-content",
                    ".jobs-description-content__text", ".jobs-description__container",
                    ".show-more-less-html__markup", ".description__text"],
    },
    applySelectors: [".jobs-apply-button", "#jobs-apply-button-id", "button.jobs-apply-button",
                     "a.jobs-apply-button", ".jobs-s-apply button", "button.apply-button", "a.apply-button"],
  };

  const indeed = {
    name: "indeed",
    version: "1",
    match: (u) => /(^|\.)indeed\.[a-z.]+$/.test(u.hostname),
    jobKey(u) {
      const m = u.search.match(/[?&](?:jk|vjk)=([0-9a-f]{8,})/i);
      return m ? `indeed:${m[1].toLowerCase()}` : null;
    },
    fields: {
      title: ['h1[data-testid="jobsearch-JobInfoHeader-title"]', ".jobsearch-JobInfoHeader-title",
              '[data-testid="jobsearch-JobInfoHeader-title"]', ".jobsearch-RightPane h1", "main h1"],
      company: ['[data-testid="inlineHeader-companyName"]', '[data-company-name="true"]',
                ".jobsearch-InlineCompanyRating div", ".jobsearch-CompanyInfoContainer a"],
      location: ['[data-testid="inlineHeader-companyLocation"]', '[data-testid="job-location"]',
                 '[data-testid="jobsearch-JobInfoHeader-companyLocation"]', ".jobsearch-JobInfoHeader-subtitle > div:last-child"],
      description: ["#jobDescriptionText", ".jobsearch-jobDescriptionText", '[data-testid="jobDescriptionText"]'],
    },
    applySelectors: ["#indeedApplyButton", 'button[id^="indeedApplyButton"]', '[data-testid="indeedApplyButton-test"]',
                     "#applyButtonLinkContainer a", "#applyButtonLinkContainer button", ".jobsearch-IndeedApplyButton-newDesign"],
  };

  const ADAPTERS = [linkedin, indeed];

  function adapterFor(url) {
    const u = new URL(url);
    return ADAPTERS.find((a) => a.match(u)) || null;
  }

  function extract(adapter) {
    const f = adapter ? adapter.fields : null;
    let job = { title: "", company: "", location: "", employment_type: "", description: "" };
    if (f) {
      job.title = textOf(first(f.title));
      job.company = textOf(first(f.company));
      job.location = textOf(first(f.location));
      job.description = textOf(first(f.description));
    }
    const ld = jsonLdJob();
    if (ld) {
      const j = fromJsonLd(ld);
      for (const k of Object.keys(job)) if (!job[k] || (k === "description" && job[k].length < 120)) job[k] = j[k] || job[k];
    }
    if (job.description.length < 120) job.description = heuristicDescription() || job.description;
    if (!job.title) job.title = clean(document.title.split(/\s[|\-–]\s/)[0]);
    job.description = job.description.replace(/^(about the job|job description|full job description)\s*/i, "");
    job.adapter = adapter ? adapter.name : "generic";
    job.adapter_version = adapter ? adapter.version : "1";
    job.source = adapter ? adapter.name : (ld ? "jsonld" : "generic");
    job.url = location.href;
    return job;
  }

  function isApplyControl(adapter, el) {
    const ctl = el.closest("button, a, [role=button], input[type=submit]");
    if (!ctl) return false;
    const label = clean(ctl.getAttribute("aria-label") || ctl.innerText || ctl.value || "");
    if (NOT_APPLY.test(label)) return false;
    if (adapter && adapter.applySelectors.some((s) => { try { return ctl.matches(s) || !!ctl.closest(s); } catch (_) { return false; } })) return true;
    const short = label.replace(/\s+to\s+.+$/i, "").replace(/\s*\(.*\)$/, "");
    return APPLY_TEXT.test(short);
  }

  CV.adapters = { ADAPTERS, adapterFor, extract, isApplyControl, APPLY_TEXT };
})();
