// "Check this copy" panel: run the same four fixed cases as /selfcheck, one after another.
// Local requests only: the check does not need the internet.
export const CHECK_CASE_KEYS = ["epa_fig2b", "custom_example", "plain_fd", "plain_fd_336"];
export const CHECK_CASE_URL = "/api/selfcheck/case/";
export const CHECKING_TEXT = "Checking...";

const FALLBACK_LABELS = {
  epa_fig2b: "EPA Fig2b example",
  custom_example: "Custom example",
  plain_fd: "Plain finite-difference case (72-hour wait)",
  plain_fd_336: "Plain finite-difference case (336-hour wait)",
};

function fixed3(value) {
  const n = Number(value);
  return Number.isFinite(n) ? n.toFixed(3) : "–";
}

export function shortLine(result) {
  if (!result || result.answer == null || !Number.isFinite(Number(result.answer))) {
    return "The answer could not be computed.";
  }
  const unit = result.unit ? ` ${result.unit}` : "";
  const answer = `${fixed3(result.answer)}${unit}`;
  if (result.expected_low == null || result.expected_high == null) return `Answer ${answer}.`;
  const range = `${fixed3(result.expected_low)}–${fixed3(result.expected_high)}${unit}`;
  const gap = Number(result.gap_pct);
  const gapText = Number.isFinite(gap) ? `, gap ${gap >= 0 ? "+" : ""}${gap.toFixed(2)}%` : "";
  return `Answer ${answer}, expected ${range}${gapText}.`;
}

export function summaryLine(results, total = results.length) {
  const passed = results.filter((result) => result && result.passed === true).length;
  if (total > 0 && passed === total) return `${total} of ${total} passed`;
  return `${passed} of ${total} passed. FAIL: one or more cases did not pass.`;
}

function failedResult(key) {
  const label = FALLBACK_LABELS[key] || key;
  return {
    key, label, unit: "", answer: null, expected_low: null, expected_high: null,
    gap_pct: null, passed: false, status: "FAIL",
    line: `${label}: the answer could not be computed, FAIL.`,
  };
}

function addRow(rows, result, index) {
  const doc = rows.ownerDocument;
  const passed = result.passed === true;
  const li = doc.createElement("li");
  li.className = `check-row ${passed ? "pass" : "fail"}`;
  const name = doc.createElement("span");
  name.className = "check-name";
  name.textContent = String(result.label || result.key || `Case ${index + 1}`);
  const detail = doc.createElement("span");
  detail.className = "check-detail";
  detail.textContent = shortLine(result);
  const badge = doc.createElement("span");
  badge.className = `check-badge ${passed ? "pass" : "fail"}`;
  badge.textContent = passed ? "PASS" : "FAIL";
  li.appendChild(name);
  li.appendChild(detail);
  li.appendChild(badge);
  rows.appendChild(li);
  return li;
}

// Open/close, focus, sequential rows, one summary line and one live-region announcement.
export function wireCheckCopy({ dialog, rows, summary, openButton, closeButton, announce, runCase, keys = CHECK_CASE_KEYS }) {
  if (!dialog || !rows || !summary || !openButton) return null;
  let seq = 0;

  function isCurrent(my) {
    return dialog.open && my === seq;
  }

  function reset() {
    if (typeof rows.replaceChildren === "function") rows.replaceChildren();
    else rows.textContent = "";
    summary.textContent = CHECKING_TEXT;
    summary.className = "check-summary";
  }

  async function runAll() {
    const my = ++seq;
    reset();
    const results = [];
    for (let i = 0; i < keys.length; i++) {
      if (!isCurrent(my)) return;
      let result = null;
      try {
        result = typeof runCase === "function" ? await runCase(keys[i]) : null;
      } catch {
        result = null;
      }
      if (!isCurrent(my)) return;
      if (!result || typeof result !== "object") result = failedResult(keys[i]);
      else if (typeof result.passed !== "boolean") result = { ...result, passed: result.passed === true };
      results.push(result);
      addRow(rows, result, i);
    }
    if (!isCurrent(my)) return;
    const line = summaryLine(results, keys.length);
    const allPassed = results.every((result) => result.passed === true);
    summary.textContent = line;
    summary.className = `check-summary ${allPassed ? "pass" : "fail"}`;
    if (typeof announce === "function") announce(line);
  }

  function returnFocus() {
    if (typeof openButton.focus === "function") openButton.focus();
  }

  function open() {
    if (dialog.open) return;
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
    if (typeof dialog.focus === "function") dialog.focus();
    runAll();
  }

  function close() {
    seq++;
    if (typeof dialog.close === "function") {
      if (dialog.open) dialog.close();
    } else {
      dialog.removeAttribute("open");
    }
    returnFocus();
  }

  openButton.addEventListener("click", (e) => {
    if (e && typeof e.preventDefault === "function") e.preventDefault();
    open();
  });
  if (closeButton) closeButton.addEventListener("click", () => close());
  dialog.addEventListener("close", () => {
    seq++;
    returnFocus();
  });
  dialog.addEventListener("cancel", (e) => {
    if (e && typeof e.preventDefault === "function") e.preventDefault();
    close();
  });
  dialog.addEventListener("keydown", (e) => {
    if (e && e.key === "Escape") {
      if (typeof e.preventDefault === "function") e.preventDefault();
      close();
    }
  });
  dialog.addEventListener("click", (e) => {
    if (e && e.target === dialog) close();
  });
  return { open, close };
}
