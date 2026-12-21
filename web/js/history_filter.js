// Pure helpers for filtering the chapter 3 competing-histories list.

export const HIST_EMPTY_TEXT = "No history has that name or value.";

export function normalizeHistoryQuery(value) {
  return String(value ?? "")
    .toLowerCase()
    .replace(/,/g, "")
    .replace(/[\u00b5\u03bc]/g, "u")
    .replace(/\s+/g, " ")
    .trim();
}

export function filterHistories(texts, query) {
  const q = normalizeHistoryQuery(query);
  const matched = texts.map((text) => !q || normalizeHistoryQuery(text).includes(q));
  const shown = matched.filter(Boolean).length;
  const total = texts.length;
  return {
    matched,
    shown,
    total,
    countText: `${shown} of ${total} histories`,
    empty: Boolean(q) && shown === 0,
  };
}
