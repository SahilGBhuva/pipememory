// Words used here: local glossary links inside Help. No dependency, no request.
export const GLOSSARY_TITLE = "Words used here";
export const GLOSSARY_TERMS = [
  { key: "detection-limit", term: "detection limit" },
  { key: "budget", term: "budget" },
  { key: "sample-wait-check", term: "sample wait check" },
  { key: "sigma", term: "sigma" },
  { key: "stagnation", term: "stagnation" },
  { key: "forecast-day", term: "forecast day" },
  { key: "ensemble", term: "ensemble" },
  { key: "case", term: "case" },
  { key: "data-check", term: "data check" },
];

// Each Field table label and each Detection limits panel label gets one small link.
// The target is a focusable word or term in the Help glossary.
export const GLOSSARY_LINKS = [
  { scope: "field", label: "flush day", select: "#fi-h-start", target: "glossary-word-flush-day", term: "flush day" },
  { scope: "field", label: "stagnation", select: "#fi-h-tau", target: "glossary-stagnation", term: "stagnation" },
  { scope: "field", label: "sampled", select: "#fi-h-sampled", target: "glossary-word-sampled", term: "sampled" },
  { scope: "field", label: "µg/L", select: "#fi-h-value", target: "glossary-word-ugl", term: "µg/L" },
  { scope: "field", label: "DL", select: "#fi-h-dl", target: "glossary-detection-limit", term: "detection limit" },
  { scope: "field", label: "source", select: "#fi-h-source", target: "glossary-word-source", term: "source" },
  { scope: "panel", label: "Detection limits", select: "#field-limits-h", target: "glossary-detection-limit", term: "detection limit" },
  { scope: "panel", label: "Unit", select: "#field-limits .field-limits-unit", target: "glossary-word-unit", term: "unit" },
];

export function glossaryAriaLabel(term) {
  return `What is ${term}?`;
}

export function glossaryLinkHtml(term, target) {
  const t = String(term ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const id = String(target ?? "").replace(/[^a-zA-Z0-9_-]/g, "");
  return `<a class="glossary-link" href="#${id}" data-glossary-target="${id}" aria-label="${glossaryAriaLabel(t)}">?</a>`;
}

function makeLink(def, doc) {
  const a = doc.createElement("a");
  a.className = "glossary-link";
  a.setAttribute("href", `#${def.target}`);
  a.setAttribute("data-glossary-target", def.target);
  a.setAttribute("aria-label", glossaryAriaLabel(def.term));
  a.textContent = "?";
  return a;
}

function alreadyLinked(el) {
  let sib = el && el.nextSibling;
  while (sib) {
    if (sib.className && String(sib.className).split(/\s+/).includes("glossary-link")) return true;
    sib = sib.nextSibling;
  }
  return false;
}

// Add the small links after the existing labels in the Field table and Detection limits panel.
// The label text stays unchanged. Table header text moves to a span with the same id so
// every input aria-labelledby name stays the same.
export function decorateGlossaryLinks(root, doc = null) {
  const d = doc || (typeof document !== "undefined" ? document : null);
  if (!root || typeof root.querySelector !== "function" || !d || typeof d.createElement !== "function") return 0;
  let added = 0;
  for (const def of GLOSSARY_LINKS) {
    const el = root.querySelector(def.select);
    if (!el || typeof el.setAttribute !== "function") continue;
    if (def.scope === "field") {
      if (typeof el.querySelector === "function" && el.querySelector(".glossary-link")) continue;
      const label = String(def.label);
      const span = d.createElement("span");
      span.className = "field-th-label";
      if (el.id) span.id = el.id;
      span.textContent = label;
      el.removeAttribute("id");
      el.setAttribute("aria-label", label);
      el.textContent = "";
      el.appendChild(span);
      el.appendChild(makeLink(def, d));
    } else {
      const parent = el.parentNode;
      if (!parent || alreadyLinked(el)) continue;
      const a = makeLink(def, d);
      if (typeof parent.insertBefore === "function") parent.insertBefore(a, el.nextSibling);
      else parent.appendChild(a);
    }
    added++;
  }
  return added;
}

export function wireGlossary({ doc, openAt } = {}) {
  if (!doc || typeof doc.addEventListener !== "function") return null;
  doc.addEventListener("click", (e) => {
    const target = e && e.target;
    const link = target && typeof target.closest === "function" ? target.closest(".glossary-link") : null;
    if (!link) return;
    if (e && typeof e.preventDefault === "function") e.preventDefault();
    const key = typeof link.getAttribute === "function" ? link.getAttribute("data-glossary-target") : "";
    if (key && typeof openAt === "function") openAt(key, link);
  });
  return { open: (key, link = null) => { if (key && typeof openAt === "function") openAt(key, link); } };
}
