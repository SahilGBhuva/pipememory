// "What is new" panel: show the top section of the app's own CHANGELOG.md.
// No outside request: the page reads the local /api/whats-new endpoint only.
export const WHATS_NEW_URL = "/api/whats-new";
export const WHATS_NEW_EMPTY = "No change list in this copy.";
export const WHATS_NEW_OPENED = "What is new panel opened.";

export function whatsNewModel(data) {
  const empty = { empty: true, heading: "", blocks: [] };
  if (!data || data.available !== true) return empty;
  const heading = String(data.heading ?? "").replace(/\s+/g, " ").trim();
  const blocks = [];
  for (const block of Array.isArray(data.blocks) ? data.blocks : []) {
    const kind = block && block.kind === "sub" ? "sub" : block && block.kind === "item" ? "item" : "text";
    const text = String((block && block.text) ?? "").replace(/\s+/g, " ").trim();
    if (text) blocks.push({ kind, text });
  }
  if (!heading && !blocks.length) return empty;
  return { empty: false, heading, blocks };
}

export function renderWhatsNew(body, data) {
  const model = whatsNewModel(data);
  const doc = body.ownerDocument;
  const nodes = [];
  if (model.empty) {
    const p = doc.createElement("p");
    p.className = "small whats-new-empty";
    p.textContent = WHATS_NEW_EMPTY;
    nodes.push(p);
  } else {
    if (model.heading) {
      const h = doc.createElement("h3");
      h.className = "whats-new-topic";
      h.textContent = model.heading;
      nodes.push(h);
    }
    let list = null;
    for (const block of model.blocks) {
      if (block.kind === "item") {
        if (!list) {
          list = doc.createElement("ul");
          list.className = "help-steps whats-new-list";
          nodes.push(list);
        }
        const li = doc.createElement("li");
        li.textContent = block.text;
        list.appendChild(li);
      } else {
        list = null;
        const el = doc.createElement(block.kind === "sub" ? "h4" : "p");
        el.className = block.kind === "sub" ? "whats-new-sub" : "small";
        el.textContent = block.text;
        nodes.push(el);
      }
    }
  }
  if (typeof body.replaceChildren === "function") body.replaceChildren(...nodes);
  else {
    body.textContent = "";
    for (const node of nodes) body.appendChild(node);
  }
  return model;
}

// Wire the panel: open/close, focus, one live-region line, and a quiet empty line on any failure.
export function wireWhatsNew({ dialog, body, openButton, closeButton, announce, load }) {
  if (!dialog || !body || !openButton) return null;

  async function fill() {
    let data = null;
    try {
      data = typeof load === "function" ? await load() : null;
    } catch {
      data = null;
    }
    if (!dialog.open) return;
    renderWhatsNew(body, data);
  }

  function returnFocus() {
    if (typeof openButton.focus === "function") openButton.focus();
  }

  function open() {
    if (dialog.open) return;
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
    if (typeof dialog.focus === "function") dialog.focus();
    if (typeof announce === "function") announce(WHATS_NEW_OPENED);
    fill();
  }

  function close() {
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
  dialog.addEventListener("close", returnFocus);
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
