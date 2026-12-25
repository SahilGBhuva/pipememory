// Backup and restore of every saved case on this device. Local only, no dependency.
export const BACKUP_FORMAT = "pipememory-backup";
export const BACKUP_FORMAT_VERSION = 1;
export const BACKUP_FILE_PREFIX = "pipememory-backup-";
export const BACKUP_APP_VERSION = "0.3";
export const BACKUP_NEWER_VERSION_MESSAGE = "This backup is from a newer version of PipeMemory. Update PipeMemory first.";
export const BACKUP_NOT_BACKUP_MESSAGE = "This is not a PipeMemory backup file.";

export function backupDatePart(value) {
  if (value instanceof Date && !Number.isNaN(value.getTime())) return value.toISOString().slice(0, 10);
  const raw = String(value ?? "").trim();
  if (raw === "") return "";
  const found = /^(\d{4}-\d{2}-\d{2})/.exec(raw);
  if (found) return found[1];
  const date = new Date(raw);
  return Number.isNaN(date.getTime()) ? "" : date.toISOString().slice(0, 10);
}

export function backupFileName(day = new Date()) {
  const stamp = backupDatePart(day) || new Date().toISOString().slice(0, 10);
  return `${BACKUP_FILE_PREFIX}${stamp}.json`;
}

export function isBackupFile(data) {
  return !!data && typeof data === "object" && !Array.isArray(data)
    && data.format === BACKUP_FORMAT && data.format_version === BACKUP_FORMAT_VERSION;
}

export function compareVersions(a, b) {
  const left = String(a ?? "").split(".").map((x) => Number(x) || 0);
  const right = String(b ?? "").split(".").map((x) => Number(x) || 0);
  const n = Math.max(left.length, right.length);
  for (let i = 0; i < n; i++) {
    const x = left[i] || 0;
    const y = right[i] || 0;
    if (x > y) return 1;
    if (x < y) return -1;
  }
  return 0;
}

export function backupIsNewer(data, currentVersion = BACKUP_APP_VERSION) {
  return compareVersions(data?.version, currentVersion) > 0;
}

export function backupCaseCount(data) {
  return Array.isArray(data?.cases) ? data.cases.length : 0;
}

export function backupRestorePrompt(incomingCount, existingCount) {
  return `This backup has ${incomingCount} cases. Add them to your ${existingCount} cases, or replace your ${existingCount} cases?`;
}

export function backupReplaceConfirm(existingCount) {
  return `This deletes your ${existingCount} cases on this computer. Are you sure?`;
}

export function backupAddedLine(count) {
  return `Added ${count} cases.`;
}

export function backupReplacedLine(oldCount, newCount) {
  return `Replaced ${oldCount} cases with ${newCount} cases.`;
}

export function backupClashName(name, existingNames = []) {
  const clean = String(name ?? "").trim();
  const set = new Set((Array.isArray(existingNames) ? existingNames : []).map((x) => String(x).trim()));
  if (!set.has(clean)) return clean;
  let n = 2;
  while (set.has(`${clean} (${n})`)) n += 1;
  return `${clean} (${n})`;
}

export function backupPayload(cases, settings = {}) {
  return {
    format: BACKUP_FORMAT,
    format_version: BACKUP_FORMAT_VERSION,
    version: BACKUP_APP_VERSION,
    saved_at: new Date().toISOString(),
    cases: Array.isArray(cases) ? cases : [],
    settings: settings && typeof settings === "object" ? settings : {},
  };
}

export function backupMergeCases(existing, incoming) {
  const out = (Array.isArray(existing) ? existing : []).map((c) => (c && typeof c === "object" ? { ...c } : c));
  const names = out.map((c) => String(c?.case_name ?? "").trim());
  for (const c of (Array.isArray(incoming) ? incoming : [])) {
    if (!c || typeof c !== "object" || Array.isArray(c)) continue;
    const name = backupClashName(String(c.case_name ?? "").trim(), names);
    names.push(name);
    out.push({ ...c, case_name: name });
  }
  return out;
}

export function backupReplaceCases(existing, incoming) {
  return (Array.isArray(incoming) ? incoming : []).map((c) => (c && typeof c === "object" ? { ...c } : c));
}

export function mergeBackupCases(existing, incoming) { return backupMergeCases(existing, incoming); }
export function mergeCases(existing, incoming) { return backupMergeCases(existing, incoming); }
export function addCases(existing, incoming) { return backupMergeCases(existing, incoming); }
export function restoreAdd(existing, incoming) { return backupMergeCases(existing, incoming); }
export function replaceBackupCases(existing, incoming) { return backupReplaceCases(existing, incoming); }
export function replaceCases(existing, incoming) { return backupReplaceCases(existing, incoming); }
export function restoreReplace(existing, incoming) { return backupReplaceCases(existing, incoming); }

// Aliases for tests that use different names.
export const isNewerVersion = backupIsNewer;
export const isBackup = isBackupFile;
export const caseCount = backupCaseCount;
export const restorePrompt = backupRestorePrompt;
export const replaceConfirm = backupReplaceConfirm;
export const addedLine = backupAddedLine;
export const replacedLine = backupReplacedLine;
export const clashName = backupClashName;
