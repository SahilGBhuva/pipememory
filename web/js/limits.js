// Limits panel: fixed words in the page, local only, with copy and print.
// It never reads a case or computes a number. The same text shows with no result.
export const LIMITS_PRINT_URL = "/api/limits/print";
export const LIMITS_OPENED = "Limits panel opened.";
export const LIMITS_CLOSED = "Limits panel closed.";
export const LIMITS_COPY_TEXT = "COPY LIMITS";
export const LIMITS_COPIED_TEXT = "COPIED";
export const LIMITS_COPY_FALLBACK_LABEL = "Limits text";
export const LIMITS_COPIED_MS = 1600;

export const LIMITS_PLAIN_TEXT = [
  "Limits",
  "",
  "What the tool does",
  "It reads the Field rows and shows the day forecast range in µg/L for the chosen forecast day and sample wait. It also ranks the next test to run and explains why.",
  "",
  "What it assumes",
  "- The rows are from the same water and use the same lab method.",
  "- Flow and mixing do not change in a way the Field rows do not show.",
  "- The detection limit on each row is correct. A result below the detection limit is a non-detect, not zero.",
  "- The Field table is complete and the flush log is confirmed when you tick the flush log box.",
  "",
  "What it cannot tell you",
  "- It cannot tell you about a sample from another place or another lab method.",
  "- It cannot tell you anything when there are fewer than 6 points.",
  "- It cannot tell you the cause of a change in the day forecast range.",
  "- It cannot tell you the true benzene level outside the day forecast range in µg/L.",
  "",
  "When to look again",
  "A day forecast range, a sample wait or a value near the detection limit needs more samples before a decision. The Data warnings under the Field table say when the data is thin.",
].join("\n");

const clean = (value) => String(value ?? "").replace(/\s+/g, " ").trim();

// Plain words from the fixed panel markup. Falls back to the same fixed constant.
export function limitsPlainText(dialog) {
  try {
    if (dialog && typeof dialog.querySelector === "function") {
      const titleEl = dialog.querySelector("#limits-h");
      const root = dialog.querySelector("#limits-text");
      if (titleEl && root && typeof root.querySelectorAll === "function") {
        const blocks = [];
        const title = clean(titleEl.textContent);
        if (title) blocks.push(title);
        for (const section of Array.from(root.querySelectorAll(".limits-section"))) {
          const headingEl = typeof section.querySelector === "function" ? section.querySelector("h3") : null;
          const heading = clean(headingEl && headingEl.textContent);
          if (!heading) continue;
          const lines = [heading];
          const items = typeof section.querySelectorAll === "function"
            ? Array.from(section.querySelectorAll("li")) : [];
          if (items.length) {
            for (const el of items) {
              const text = clean(el.textContent);
              if (text) lines.push(`- ${text}`);
            }
          } else {
            const ps = typeof section.querySelectorAll === "function"
              ? Array.from(section.querySelectorAll("p")) : [];
            for (const el of ps) {
              const text = clean(el.textContent);
              if (text) lines.push(text);
            }
          }
          if (lines.length > 1) blocks.push(lines.join("\n"));
        }
        if (blocks.length > 1) return blocks.join("\n\n");
      }
    }
  } catch {}
  return LIMITS_PLAIN_TEXT;
}

const FOCUSABLE = 'button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

// Wire the panel: both links open it, Esc/CLOSE close it, focus returns to the link,
// Tab stays inside, one announcement on open and one on close, and copy/print stay local.
export function wireLimits({ dialog, openers = [], openButton = null, closeButton, copyButton, printButton,
                              fallback, box, announce, notify, copyText, printPage,
                              setTimeoutFn, clearTimeoutFn } = {}) {
  if (!dialog) return null;
  const later = typeof setTimeoutFn === "function" ? setTimeoutFn : setTimeout;
  const clearLater = typeof clearTimeoutFn === "function" ? clearTimeoutFn : clearTimeout;
  const links = [...(Array.isArray(openers) ? openers : openers ? [openers] : []),
    ...(openButton ? [openButton] : [])].filter(Boolean);

  let opener = null;
  let isOpen = false;
  let closedHandled = true;
  let copiedTimer = null;

  function stopCopied() {
    if (copiedTimer != null) { clearLater(copiedTimer); copiedTimer = null; }
  }

  function hideFallback() {
    if (!fallback) return;
    fallback.hidden = true;
    if (typeof fallback.setAttribute === "function") fallback.setAttribute("hidden", "");
  }

  function resetCopyState() {
    stopCopied();
    if (copyButton) copyButton.textContent = LIMITS_COPY_TEXT;
    hideFallback();
  }

  function showFallback(text) {
    if (box) box.value = text;
    if (fallback) {
      fallback.hidden = false;
      if (typeof fallback.removeAttribute === "function") fallback.removeAttribute("hidden");
    }
    if (box) {
      if (typeof box.focus === "function") box.focus();
      if (typeof box.select === "function") box.select();
      if (typeof box.setSelectionRange === "function") {
        try { box.setSelectionRange(0, String(box.value ?? text).length); } catch {}
      }
    }
  }

  function hidden(el) {
    let node = el;
    while (node && node !== dialog) {
      if (node.hidden === true) return true;
      if (typeof node.getAttribute === "function" && node.getAttribute("hidden") !== null) return true;
      node = node.parentElement || node.parentNode;
    }
    return false;
  }

  function focusables() {
    let nodes = [];
    try {
      if (typeof dialog.querySelectorAll === "function") {
        nodes = Array.from(dialog.querySelectorAll(FOCUSABLE));
      }
    } catch {}
    return nodes.filter((el) => !hidden(el) && !el.disabled && typeof el.focus === "function");
  }

  function trapTab(e) {
    if (!e || e.key !== "Tab") return;
    const items = focusables();
    if (!items.length) {
      if (typeof e.preventDefault === "function") e.preventDefault();
      if (typeof dialog.focus === "function") dialog.focus();
      return;
    }
    const doc = dialog.ownerDocument || (typeof document !== "undefined" ? document : null);
    const active = doc ? doc.activeElement : null;
    const index = items.indexOf(active);
    if (e.shiftKey) {
      if (index <= 0) {
        if (typeof e.preventDefault === "function") e.preventDefault();
        items[items.length - 1].focus();
      }
    } else if (index === -1 || index === items.length - 1) {
      if (typeof e.preventDefault === "function") e.preventDefault();
      items[0].focus();
    }
  }

  function returnFocus() {
    const target = opener || links[0] || null;
    opener = null;
    if (target && typeof target.focus === "function") target.focus();
  }

  function open(trigger) {
    if (dialog.open || isOpen) return;
    opener = trigger || links[0] || null;
    isOpen = true;
    closedHandled = false;
    resetCopyState();
    if (typeof dialog.showModal === "function") {
      if (!dialog.open) dialog.showModal();
    } else {
      dialog.setAttribute("open", "");
    }
    if (typeof dialog.focus === "function") dialog.focus();
    if (typeof announce === "function") announce(LIMITS_OPENED);
  }

  function finishClose() {
    if (closedHandled) return;
    closedHandled = true;
    isOpen = false;
    stopCopied();
    returnFocus();
    if (typeof announce === "function") announce(LIMITS_CLOSED);
  }

  function close() {
    if (closedHandled && !dialog.open) return;
    isOpen = false;
    stopCopied();
    if (typeof dialog.close === "function") {
      if (dialog.open) dialog.close();
      finishClose();
    } else {
      if (typeof dialog.removeAttribute === "function") dialog.removeAttribute("open");
      finishClose();
    }
  }

  for (const link of links) {
    link.addEventListener("click", (e) => {
      if (e && typeof e.preventDefault === "function") e.preventDefault();
      open(link);
    });
  }
  if (closeButton) closeButton.addEventListener("click", () => close());
  dialog.addEventListener("close", () => finishClose());
  dialog.addEventListener("cancel", (e) => {
    if (e && typeof e.preventDefault === "function") e.preventDefault();
    close();
  });
  dialog.addEventListener("keydown", (e) => {
    if (!e) return;
    if (e.key === "Escape") {
      if (typeof e.preventDefault === "function") e.preventDefault();
      close();
      return;
    }
    trapTab(e);
  });
  dialog.addEventListener("click", (e) => {
    if (e && e.target === dialog) close();
  });

  if (copyButton) copyButton.addEventListener("click", () => {
    stopCopied();
    const text = limitsPlainText(dialog);
    if (!text) return;
    Promise.resolve()
      .then(() => (typeof copyText === "function" ? copyText(text) : Promise.reject(new Error("Copy is not available."))))
      .then(() => {
        copyButton.textContent = LIMITS_COPIED_TEXT;
        hideFallback();
        copiedTimer = later(() => {
          copiedTimer = null;
          copyButton.textContent = LIMITS_COPY_TEXT;
        }, LIMITS_COPIED_MS);
      })
      .catch(() => {
        copyButton.textContent = LIMITS_COPY_TEXT;
        showFallback(text);
        if (typeof notify === "function") {
          notify("Copy is not allowed here. The limits text is selected below: copy it by hand.", true);
        }
      });
  });

  if (printButton) printButton.addEventListener("click", () => {
    if (typeof printPage === "function") printPage();
  });

  return { open, close };
}
