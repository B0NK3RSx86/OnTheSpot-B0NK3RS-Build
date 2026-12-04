// Modified for OnTheSpot-B0NK3RS-Build by B0NK3RS (2026). Changes: see docs/CHANGELOG.md
import {
  AccountHealth,
  AccountItem,
  DownloadProfile,
  DownloadQueueItem,
  LogEntry,
  NotificationBannerItem,
  OTSConfig,
  PendingQueueItem,
  QueueBatchAction,
  SearchResultItem,
  SpotifyCompanionPairing,
  SystemDiagnostics,
  UpdateInfo,
  YouTubeAuthentication,
  YouTubeAuthenticationStatus
} from "../types";

const config = {
  // Production UI is served by FastAPI, so use the current browser origin.
  // This also works behind Unraid's host/IP and reverse proxies.
  api_url: import.meta.env.VITE_API_URL || window.location.origin,
};

const DEFAULT_URL = config.api_url;
const STORAGE_KEY = "OTS_FASTAPI_URL";

export const DEFAULT_CONFIG: OTSConfig = await fetchOTSConfig()

// Default Download Profiles
export const DEFAULT_PROFILES: DownloadProfile[] = await fetchProfiles();

export function getTargetBackendUrl(): string {
  if (typeof window === "undefined") return DEFAULT_URL;
  return localStorage.getItem(STORAGE_KEY) || DEFAULT_URL;
}

export function setTargetBackendUrl(url: string): void {
  if (typeof window === "undefined") return;
  const cleaned = url.trim().replace(/\/$/, "");
  if (!cleaned) {
    localStorage.removeItem(STORAGE_KEY);
  } else {
    localStorage.setItem(STORAGE_KEY, cleaned);
  }
}

function getEndpoint(path: string): string {
  const base = getTargetBackendUrl().replace(/\/$/, "");
  const cleanPath = path.startsWith("/") ? path : `/${path}`;
  return `${base}${cleanPath}`;
}

async function request(
  path: string,
  options: RequestInit = {}
): Promise<Response> {
  const url = getEndpoint(path);
  const headers = new Headers(options.headers || {});
  if (
    !headers.has("Content-Type") &&
    options.body &&
    !(typeof FormData !== "undefined" && options.body instanceof FormData)
  ) {
    headers.set("Content-Type", "application/json");
  }
  return fetch(url, { ...options, headers });
}

export async function checkServerHealth(): Promise<{
  status: "online" | "offline";
  version: string;
  target: string;
}> {
  const target = getTargetBackendUrl();
  if (target) {
    try {
      const res = await fetch(`${target}/config/get`, { signal: AbortSignal.timeout(2000) });
      if (res.ok) {
        const data = await res.json();
        return { status: "online", version: data.version || "FastAPI Engine", target };
      }
    } catch {
      // Offline
    }
  }
  return {
    status: "offline",
    version: "",
    target: target || "No target backend URL configured",
  };
}

export async function testBackendConnection(targetUrl: string): Promise<boolean> {
  // Test the address that was typed in, not the one saved before.
  const target = (targetUrl || getTargetBackendUrl()).trim().replace(/\/+$/, "");
  if (!target) return false;
  try {
    const res = await fetch(`${target}/config/get`, { signal: AbortSignal.timeout(2500) });
    return res.ok;
  } catch {
    return false;
  }
}

export async function fetchOTSConfig(): Promise<OTSConfig> {
  const res = await request("/config/get");
  if (!res.ok) throw new Error("Failed to fetch configuration");
  return await res.json();
}

export async function saveOTSConfig(): Promise<boolean> {
  try {
    const res = await request("/config/save", { method: "POST" });
    return res.ok;
  } catch (err) {
    console.error("Save config failed:", err);
    return false;
  }
}

export async function resetOTSConfig(): Promise<OTSConfig> {
  const res = await request("/config/reset", { method: "POST" });
  if (!res.ok) throw new Error("Failed to reset configuration");
  return await res.json();
}
export async function updateOTSConfigValue<K extends keyof OTSConfig>(
  key: K,
  value: OTSConfig[K]
): Promise<boolean> {
  const payload = {
    [key]: value,
  };

  const response = await request(`/config/set`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const errorData = await response.json();
    console.error(
      errorData.detail 
        ? (typeof errorData.detail === "string" ? errorData.detail : JSON.stringify(errorData.detail))
        : `Failed to update setting '${String(key)}' (Status ${response.status})`
    );
    return false
  } else {
    return response.ok
  }
}

export async function fetchDownloadQueue(): Promise<DownloadQueueItem[]> {
  const res = await request("/queue/downloads");
  if (!res.ok) throw new Error("Failed to fetch download queue");
  const data = await res.json();
  return Array.isArray(data) ? data : Object.values(data);
}

export async function addToQueue(
  item: string
): Promise<any> {

  const res = await request(`/query/url?q=${encodeURIComponent(item)}`, {
    method: "POST"
  });
  if (!res.ok) {
    let detail = "Failed to add to queue";
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      // body was not JSON; keep the generic message
    }
    throw new Error(detail);
  }
  return res.body
}

/**
 * Send a service link to the backend. The backend parses it and moves the
 * resulting tracks into the download queue, where downloads start
 * automatically. Resolves to false when the link is not recognised.
 */
export async function queueUrl(url: string): Promise<boolean> {
  const res = await request(`/query/url?q=${encodeURIComponent(url)}`, {
    method: "POST",
  });
  if (!res.ok) {
    let detail = "Failed to add to queue";
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      // keep the generic message
    }
    throw new Error(detail);
  }
  try {
    const body = await res.json();
    return body !== false && body !== null;
  } catch {
    return true;
  }
}

export interface CatalogSearchFilters {
  tracks?: boolean;
  albums?: boolean;
  playlists?: boolean;
  artists?: boolean;
  podcasts?: boolean;
  movies?: boolean;
}

/** Resolve a playable preview URL for a search result (absolute URL). */
export async function fetchPreviewUrl(item: SearchResultItem): Promise<string> {
  if (item.preview_url) return item.preview_url;
  const params = new URLSearchParams({
    service: item.item_service,
    id: item.item_id || "",
    url: item.url || "",
    isrc: item.isrc || "",
    title: item.name || "",
    artist: item.artist || "",
    duration: String(item.duration_seconds || 0),
  });
  const res = await request(`/preview?${params.toString()}`);
  if (!res.ok) {
    let detail = "No preview available for this track";
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      // keep default
    }
    throw new Error(detail);
  }
  const data = await res.json();
  const url: string = data.url;
  return url.startsWith("/") ? `${getTargetBackendUrl()}${url}` : url;
}

export async function searchCatalog(
  query: string,
  filters: CatalogSearchFilters,
  services: string[]
): Promise<SearchResultItem[]> {
  const res = await request("/search", {
    method: "POST",
    body: JSON.stringify({ q: query, filters, services }),
  });
  if (!res.ok) throw new Error(`Search failed (Status ${res.status})`);
  const data = await res.json();
  return Array.isArray(data) ? data : [];
}

export async function executeQueueAction(
  local_id: number,
  action: "cancel" | "delete" | "retry"
): Promise<void> {
  const res = await request(
    `/queue/downloads/action?lid=${encodeURIComponent(local_id)}&action=${encodeURIComponent(action)}`,
    { method: "POST" }
  );
  if (!res.ok) throw new Error("Failed to execute queue action");
}

export async function executeQueueBatchAction(
  local_ids: number[],
  action: QueueBatchAction,
  options?: { profile_id?: string }
): Promise<void> {
  const res = await request("/queue/downloads/batch", {
    method: "POST",
    body: JSON.stringify({ local_ids, action, ...options }),
  });
  if (!res.ok) throw new Error("Failed to execute batch action");
}

export async function clearCompletedDownloads(): Promise<void> {
  const res = await request("/queue/downloads/clear?status=Downloaded");
  if (!res.ok) throw new Error("Failed to clear completed downloads");
}

export async function clearFailedDownloads(): Promise<void> {
  const res = await request("/queue/downloads/clear?status=Failed");
  if (!res.ok) throw new Error("Failed to clear failed downloads");
}

export async function retryFailedDownloads(): Promise<void> {
  const res = await request("/queue/downloads/retryfailed");
  if (!res.ok) throw new Error("Failed to retry failed downloads");
}

export interface AccountLoginStatus {
  logging_in: boolean;
  retrying: boolean;
  configured: number;
  connected: number;
}

/** Whether saved accounts are still being signed in after the start. */
export async function fetchAccountLoginStatus(): Promise<AccountLoginStatus> {
  const res = await request("/accounts/status");
  if (!res.ok) throw new Error("Failed to fetch account login status");
  return await res.json();
}

/** Pause (running tracks finish, nothing new starts) or resume the queue. */
export async function setQueuePaused(paused: boolean): Promise<boolean> {
  const res = await request(`/queue/downloads/pause?paused=${paused ? "true" : "false"}`, {
    method: "POST",
  });
  if (!res.ok) throw new Error("Failed to change pause state");
  const data = await res.json();
  return Boolean(data.paused);
}

/** Stop now: running downloads go back to the front of the queue, queue pauses. */
export async function stopQueue(): Promise<number> {
  const res = await request("/queue/downloads/stop", { method: "POST" });
  if (!res.ok) throw new Error("Failed to stop downloads");
  const data = await res.json();
  return Number(data.stopped || 0);
}

export async function fetchQueuePaused(): Promise<boolean> {
  const res = await request("/queue/downloads/state");
  if (!res.ok) throw new Error("Failed to fetch queue state");
  const data = await res.json();
  return Boolean(data.paused);
}

/** Open the music (or video) download folder in Explorer / Finder. */
export async function openDownloadFolder(kind: "audio" | "video" = "audio"): Promise<void> {
  const res = await request(`/system/open-download-folder?kind=${kind}`, { method: "POST" });
  if (!res.ok) throw new Error("Could not open the download folder");
}

/** Show a finished queue item's file in Explorer / Finder. */
export async function revealQueueItem(localId: number): Promise<void> {
  const res = await request(`/queue/downloads/reveal?lid=${encodeURIComponent(localId)}`, { method: "POST" });
  if (!res.ok) throw new Error("File not found – it may have been moved or deleted.");
}

export async function fetchAccounts(): Promise<AccountItem[]> {
  const res = await request("/accounts/get");
  if (!res.ok) throw new Error("Failed to fetch accounts");
  return await res.json();
}

export async function addAccount(
  service: string,
  credentials: { username?: string; token?: string; password?: string }
): Promise<AccountItem> {
  if (credentials.password && !credentials.token) {
    credentials.token = credentials.password
  }
  const res = await request(`/accounts/add?service=${encodeURIComponent(service)}`, {
    method: "POST",
    body: JSON.stringify(credentials),
  });
  if (!res.ok) throw new Error("Failed to add account");
  const data = await res.json();
  return data.account || data;
}

export async function removeAccount(uuid: string): Promise<boolean> {
  const res = await request(`/accounts/remove?luuid=${encodeURIComponent(uuid)}`, {
    method: "POST",
  });
  return res.ok;
}

export async function reconnectAccounts(): Promise<boolean> {
  const res = await request("/accounts/reconnect", { method: "POST" });
  return res.ok;
}

export async function createSpotifyCompanionPairing(): Promise<SpotifyCompanionPairing | null> {
  const res = await request("/accounts/spotify/companion/pair", { method: "POST" });
  if (!res.ok) throw new Error("Failed to create companion pairing");
  return await res.json();
}

export async function fetchYouTubeAuthenticationStatus(): Promise<YouTubeAuthenticationStatus | null> {
  const res = await request("/accounts/youtube-auth/status");
  if (!res.ok) return null;
  return await res.json();
}

export async function configureYouTubeAuthentication(
  authentication: YouTubeAuthentication
): Promise<boolean> {
  const res = await request("/accounts/youtube-auth", {
    method: "POST",
    body: JSON.stringify(authentication),
  });
  return res.ok;
}

export async function uploadYouTubeCookies(
  file: File
): Promise<YouTubeAuthenticationStatus | null> {
  const form = new FormData();
  form.append("cookies", file);
  const res = await request("/accounts/youtube-auth/upload", {
    method: "POST",
    body: form,
  });
  if (!res.ok) throw new Error("Failed to upload YouTube cookies");
  return await res.json();
}

export async function fetchAccountHealth(): Promise<AccountHealth> {
  const res = await request("/accounts/health");
  if (!res.ok) throw new Error("Failed to fetch account health");
  return await res.json();
}

export async function fetchProfiles(): Promise<DownloadProfile[]> {
  const res = await request("/profiles");
  if (!res.ok) throw new Error("Failed to fetch download profiles");
  const data = await res.json();
  return Array.isArray(data) ? data : data.profiles || [];
}

export async function saveProfile(profile: DownloadProfile): Promise<DownloadProfile> {
  const res = await request("/profiles", {
    method: "POST",
    body: JSON.stringify(profile),
  });
  if (!res.ok) throw new Error("Failed to save profile");
  return await res.json();
}

export async function deleteProfile(profileId: string): Promise<boolean> {
  const res = await request(`/profiles/${encodeURIComponent(profileId)}`, {
    method: "DELETE",
  });
  return res.ok;
}

export async function activateProfile(profileId: string): Promise<boolean> {
  const res = await request("/profiles/active", {
    method: "POST",
    body: JSON.stringify({ profile_id: profileId }),
  });
  return res.ok;
}

export async function fetchSystemDiagnostics(): Promise<SystemDiagnostics> {
  const res = await request("/system/diagnostics");
  if (!res.ok) throw new Error("Failed to fetch system diagnostics");
  return await res.json();
}

export async function fetchUpdateInfo(force = false): Promise<UpdateInfo> {
  const suffix = force ? "?force=true" : "";
  const res = await request(`/updates/check${suffix}`);
  if (!res.ok) throw new Error("Failed to check for updates");
  return await res.json();
}

export interface LocalUpdateFile {
  kind: string;
  kind_label: string;
  version: string;
  current_version: string;
  comparison: "newer" | "same" | "older" | "unknown";
  compatible: boolean;
  problem: string;
  needs_confirmation: boolean;
  file_name: string;
  size: number;
  sha256: string;
}

export interface LocalUpdateStatus {
  current_version: string;
  runtime: {
    kind: string;
    label: string;
    supported: boolean;
    reason: string;
    location: string;
    zip_hint: string;
    translocated?: boolean;
    original_path?: string;
    fix_command?: string;
  };
  pending: LocalUpdateFile | null;
  backup: { version: string; kind: string; saved_at?: number } | null;
  last_result: { ok: boolean; from: string; to: string; source: string } | null;
  shutting_down: boolean;
  active_downloads: number;
  update_error?: string;
  progress?: { active: boolean; step: string; done: number; total: number; started: number; source?: string };
  log_path?: string;
}

export async function fetchLocalUpdateLog(): Promise<{ path: string; text: string }> {
  const res = await request("/updates/local/log", { signal: AbortSignal.timeout(4000) });
  if (!res.ok) throw new Error("Could not read the update log");
  return await res.json();
}

async function errorText(res: Response, fallback: string): Promise<string> {
  try {
    const data = await res.json();
    return typeof data?.detail === "string" ? data.detail : fallback;
  } catch {
    return fallback;
  }
}

export async function fetchLocalUpdateStatus(): Promise<LocalUpdateStatus> {
  const res = await request("/updates/local/status", { signal: AbortSignal.timeout(4000) });
  if (!res.ok) throw new Error("Could not read the update status");
  return await res.json();
}

/** Upload the zip as the raw request body (works for builds of any size). */
export async function uploadLocalUpdate(file: File): Promise<LocalUpdateFile> {
  const res = await request(`/updates/local/upload?filename=${encodeURIComponent(file.name)}`, {
    method: "POST",
    body: file,
    headers: { "Content-Type": "application/zip" },
  });
  if (!res.ok) throw new Error(await errorText(res, "The file could not be checked."));
  return await res.json();
}

export async function discardLocalUpdate(): Promise<void> {
  await request("/updates/local/upload", { method: "DELETE" });
}

export async function applyLocalUpdate(
  source: "upload" | "backup",
  mode: "now" | "after",
  allowDowngrade: boolean,
): Promise<{ from_version: string; to_version: string; active_downloads: number }> {
  const res = await request("/updates/local/apply", {
    method: "POST",
    body: JSON.stringify({ source, mode, allow_downgrade: allowDowngrade }),
  });
  if (!res.ok) throw new Error(await errorText(res, "The update could not be started."));
  return await res.json();
}

export interface LogPage {
  entries: LogEntry[];
  total: number;
  has_more: boolean;
  last_id: number;
}

/** Page through the complete log file. Without before/after: newest entries. */
export async function fetchLogs(params: {
  limit?: number;
  before?: number;
  after?: number;
  level?: string;
  q?: string;
} = {}): Promise<LogPage> {
  const search = new URLSearchParams();
  search.set("limit", String(params.limit ?? 500));
  if (params.before) search.set("before", String(params.before));
  if (params.after) search.set("after", String(params.after));
  if (params.level && params.level !== "ALL") search.set("level", params.level);
  if (params.q?.trim()) search.set("q", params.q.trim());
  const res = await request(`/logs?${search.toString()}`);
  if (!res.ok) throw new Error("Failed to fetch server logs");
  return await res.json();
}

export function logDownloadUrl(): string {
  return `${getTargetBackendUrl()}/logs/download`;
}

export interface HistoryPage {
  items: Array<NotificationBannerItem & { seq: number }>;
  total: number;
  has_more: boolean;
}

/** Notification history from the backend, newest first (unlimited). */
export async function fetchHistory(params: { limit?: number; before?: number; q?: string } = {}): Promise<HistoryPage> {
  const search = new URLSearchParams();
  search.set("limit", String(params.limit ?? 100));
  if (params.before) search.set("before", String(params.before));
  if (params.q?.trim()) search.set("q", params.q.trim());
  const res = await request(`/history?${search.toString()}`);
  if (!res.ok) throw new Error("Failed to load the notification history");
  return await res.json();
}

export async function saveHistory(items: NotificationBannerItem[]): Promise<void> {
  if (!items.length) return;
  const res = await request("/history", {
    method: "POST",
    body: JSON.stringify(
      items.map((n) => ({
        id: String(n.id),
        title: n.title || "",
        message: n.message || "",
        status: n.status || "info",
        thumbnail: n.thumbnail || "",
        url: n.url || "",
        timestamp: n.timestamp ? new Date(n.timestamp).toISOString() : new Date().toISOString(),
      }))
    ),
  });
  if (!res.ok) throw new Error("Failed to save notification history");
}

export async function clearHistoryOnServer(): Promise<void> {
  const res = await request("/history", { method: "DELETE" });
  if (!res.ok) throw new Error("Failed to clear the notification history");
}

/** Quit OnTheSpot. "now" interrupts running downloads, "after" lets them finish. */
export async function shutdownApp(mode: "now" | "after"): Promise<{ active_downloads: number }> {
  const res = await request(`/system/shutdown?mode=${mode}`, { method: "POST" });
  if (!res.ok) throw new Error("Could not quit OnTheSpot");
  return await res.json();
}

export async function clearLogs(): Promise<void> {
  const res = await request("/logs/clear", { method: "POST" });
  if (!res.ok) throw new Error("Failed to clear server logs");
}


export async function fetchPendingQueue(): Promise<PendingQueueItem[]> {
  const res = await request("/queue/pending");
  if (!res.ok) throw new Error("Failed to fetch pending queue");
  const data = await res.json();
  return Array.isArray(data.items) ? data.items : Object.values(data);
}


export async function removePendingItems(pendingIds: string[]): Promise<boolean> {
  const res = await request("/queue/pending/remove", {
    method: "POST",
    body: JSON.stringify({ pending_ids: pendingIds }),
  });
  return res.ok;
}

export async function clearAllPending(): Promise<void> {
  const res = await request("/queue/pending/clear", { method: "POST" });
  if (!res.ok) throw new Error("Failed to clear all pending items");
}

// ---------------------------------------------------------------------------
// Diagnostics → Backup & Restore

export type TransferKind = "settings" | "backup";

export interface TransferReport {
  success: boolean;
  kind: TransferKind;
  applied: number;
  ignored: number;
  skipped: { key: string; value: string; reason: string }[];
  history_restored: boolean;
  login_data: "not_included" | "skipped" | "restored";
  accounts_added: number;
  accounts_replaced: number;
}

export class TransferError extends Error {
  code: string;
  constructor(message: string, code: string) {
    super(message);
    this.code = code;
  }
}

async function transferError(res: Response, fallback: string): Promise<TransferError> {
  try {
    const data = await res.json();
    const detail = data?.detail;
    if (detail && typeof detail === "object") return new TransferError(detail.message || fallback, detail.code || "invalid");
    if (typeof detail === "string") return new TransferError(detail, "invalid");
  } catch {
    // fall through
  }
  return new TransferError(fallback, "invalid");
}

export async function exportTransfer(
  kind: TransferKind,
  includeLoginData: boolean,
  password: string
): Promise<Record<string, unknown>> {
  const res = await request("/transfer/export", {
    method: "POST",
    body: JSON.stringify({ kind, include_login_data: includeLoginData, password: includeLoginData ? password : "" }),
  });
  if (!res.ok) throw await transferError(res, "The export failed.");
  return await res.json();
}

export async function importTransfer(
  document: unknown,
  password: string,
  skipLoginData = false
): Promise<TransferReport> {
  const res = await request("/transfer/import", {
    method: "POST",
    body: JSON.stringify({ document, password, skip_login_data: skipLoginData }),
  });
  if (!res.ok) throw await transferError(res, "The import failed.");
  return await res.json();
}

// ---------------------------------------------------------------------------
// Own update channel (OnTheSpot-B0NK3RS-Build releases on GitHub)

export interface OwnUpdateFile {
  name: string;
  size: number;
  sha256: string;
  url: string;
}

export interface OwnUpdateCheck {
  product: string;
  repository: string;
  current_version: string;
  latest_version: string;
  update_available: boolean;
  published: string;
  notes: string;
  release_url: string;
  file: OwnUpdateFile | null;
  variant: string;
  supported: boolean;
  checked_at: number;
  error: string;
}

export interface OwnUpdateDownload {
  phase: "idle" | "downloading" | "verifying" | "installing" | "error" | "cancelled";
  received?: number;
  total?: number;
  speed?: number;
  error?: string;
  from_version?: string;
  to_version?: string;
  file_name?: string;
}

export interface OwnUpdateStatus {
  check: OwnUpdateCheck;
  download: OwnUpdateDownload;
  active_downloads: number;
}

async function detailOf(res: Response, fallback: string): Promise<string> {
  try {
    const data = await res.json();
    if (typeof data?.detail === "string") return data.detail;
  } catch {
    // fall through
  }
  return fallback;
}

export async function fetchOwnUpdateStatus(): Promise<OwnUpdateStatus> {
  const res = await request("/updates/own/status");
  if (!res.ok) throw new Error(await detailOf(res, "Could not read the update status."));
  return await res.json();
}

export async function checkOwnUpdate(): Promise<OwnUpdateCheck> {
  const res = await request("/updates/own/check", { method: "POST" });
  if (!res.ok) throw new Error(await detailOf(res, "The update check failed."));
  return await res.json();
}

export async function installOwnUpdate(mode: "now" | "after"): Promise<OwnUpdateDownload> {
  const res = await request("/updates/own/install", { method: "POST", body: JSON.stringify({ mode }) });
  if (!res.ok) throw new Error(await detailOf(res, "The update could not be started."));
  return await res.json();
}

export async function cancelOwnUpdate(): Promise<OwnUpdateDownload> {
  const res = await request("/updates/own/cancel", { method: "POST" });
  return await res.json();
}

/** Open a GitHub release page in the default browser (falls back to a new tab). */
export async function openExternal(url: string): Promise<void> {
  try {
    const res = await request("/system/open-url", { method: "POST", body: JSON.stringify({ url }) });
    if (res.ok && (await res.json())?.success) return;
  } catch {
    // fall through
  }
  window.open(url, "_blank", "noopener,noreferrer");
}
