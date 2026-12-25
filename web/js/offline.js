// Offline helpers: feature detection and the plain words shown when offline.
export const OFFLINE_LINE_TEXT = "Offline: this app runs on this device. Its numbers need no server.";
export const OFFLINE_FILE_MESSAGE = "This file could not be read offline.";
export function isOfflineSupported() {
  return typeof navigator !== "undefined" && "serviceWorker" in navigator;
}
export function offlineLineText() {
  return OFFLINE_LINE_TEXT;
}