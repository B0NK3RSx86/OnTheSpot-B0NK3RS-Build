// Modified for OnTheSpot-B0NK3RS-Build by B0NK3RS (2026). Changes: see docs/CHANGELOG.md
import { AppShell } from "@astryxdesign/core/AppShell";
import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { SideNav, SideNavItem, SideNavSection } from "@astryxdesign/core/SideNav";
import { StatusDot } from "@astryxdesign/core/StatusDot";
import { Theme } from "@astryxdesign/core/theme";
import { TopNav } from "@astryxdesign/core/TopNav";
import { gothicTheme } from "@astryxdesign/theme-gothic/built";
import { neutralTheme } from "@astryxdesign/theme-neutral/built";
import { stoneTheme } from "@astryxdesign/theme-stone/built";
import {
  Activity,
  Bell,
  Power,
  Download,
  ListPlus,
  Palette,
  Search,
  Sliders,
  Terminal,
  Users
} from "lucide-react";
import { useEffect, useRef, useState } from "react";

import {
  activateProfile,
  addAccount,
  addToQueue,
  checkServerHealth,
  clearAllPending,
  clearCompletedDownloads,
  clearFailedDownloads,
  clearLogs,
  configureYouTubeAuthentication,
  DEFAULT_CONFIG,
  DEFAULT_PROFILES,
  deleteProfile,
  executeQueueAction,
  executeQueueBatchAction,
  fetchAccountHealth,
  fetchAccounts,
  fetchAccountLoginStatus,
  fetchDownloadQueue,
  fetchLogs,
  fetchOTSConfig,
  fetchPendingQueue,
  fetchProfiles,
  reconnectAccounts,
  removeAccount,
  removePendingItems,
  resetOTSConfig,
  retryFailedDownloads,
  saveOTSConfig,
  saveProfile,
  searchCatalog,
  queueUrl,
  setQueuePaused,
  stopQueue,
  fetchQueuePaused,
  openDownloadFolder,
  revealQueueItem,
  updateOTSConfigValue,
  uploadYouTubeCookies,
  fetchLocalUpdateStatus,
} from "./lib/api";
import { useNotifications } from "./lib/notifications";
import {
  AccountHealth,
  AccountItem,
  DownloadProfile,
  DownloadQueueItem,
  OTSConfig,
  ParsingJob,
  PendingQueueItem,
  QueueBatchAction,
  SearchResultItem,
} from "./types";

import { AccountsManager } from "./components/AccountsManager";
import { DiagnosticsPanel } from "./components/DiagnosticsPanel";
import { DownloadQueue } from "./components/DownloadQueue";
import { LogViewer } from "./components/LogViewer";
import { NotificationBanner } from "./components/NotificationBanner";
import { NotificationHistory } from "./components/NotificationHistory";
import { QuitDialog } from "./components/QuitDialog";
import { TranslocationNotice } from "./components/TranslocationNotice";
import { ParsingPendingQueue } from "./components/ParsingPendingQueue";
import { SearchDashboard } from "./components/SearchDashboard";
import type { CatalogSearchFilters } from "./lib/api";
import { SettingsPage } from "./components/SettingsPage";

type NavigationTab = "search" | "parsing" | "queue" | "accounts" | "settings" | "diagnostics" | "logs";

export const uuid = Math.random().toString(36).substring(2, 7)

export default function App() {
  const [activeTab, setActiveTab] = useState<NavigationTab>("search");
  const [settingsFocus, setSettingsFocus] = useState<{ tab: string; field: string; n: number } | null>(null);
  // Mac only: OnTheSpot runs from a read-only copy (App Translocation).
  const [translocation, setTranslocation] = useState<{ command: string; originalPath: string } | null>(null);
  const [translocationHidden, setTranslocationHidden] = useState(() => {
    try {
      return sessionStorage.getItem("ots-translocation-hidden") === "1";
    } catch {
      return false;
    }
  });
  useEffect(() => {
    let cancelled = false;
    const check = async (attempt: number) => {
      try {
        const status = await fetchLocalUpdateStatus();
        if (cancelled) return;
        setTranslocation(
          status.runtime?.translocated
            ? { command: status.runtime.fix_command || "xattr -cr /Applications/OnTheSpot.app", originalPath: status.runtime.original_path || "" }
            : null,
        );
      } catch {
        if (!cancelled && attempt < 5) window.setTimeout(() => void check(attempt + 1), 3000);
      }
    };
    void check(0);
    return () => {
      cancelled = true;
    };
  }, []);
  const [themeMode, setThemeMode] = useState<"neutral" | "stone" | "gothic">("neutral");
  const [mode] = useState<'light' | 'dark'>('dark');
  const [notificationHistoryOpen, setNotificationHistoryOpen] = useState(false);
  const [quitOpen, setQuitOpen] = useState(false);
  const [hasNewVersion] = useState(false);

  // Real-time Notification Banner & History Hook
  const {
    notifications,
    history,
    historyTotal,
    historyHasMore,
    loadMoreHistory,
    searchHistory,
    addNotification,
    dismissNotification,
    clearHistory,
  } = useNotifications(`ots-user-${uuid}`);

  // App Data States
  const [config, setConfig] = useState<OTSConfig>(DEFAULT_CONFIG);
  const [queue, setQueue] = useState<DownloadQueueItem[]>([]);
  const [parsingJobs] = useState<ParsingJob[]>([]);
  const [pendingQueue, setPendingQueue] = useState<PendingQueueItem[]>([]);
  const [accounts, setAccounts] = useState<AccountItem[]>([]);
  const [accountHealth, setAccountHealth] = useState<AccountHealth | null>(null);
  const [profiles, setProfiles] = useState<DownloadProfile[]>(DEFAULT_PROFILES);
  const [logCount, setLogCount] = useState(0);
  const [searchResults, setSearchResults] = useState<SearchResultItem[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [downloadsPaused, setDownloadsPaused] = useState(false);
  const [serverStatus, setServerStatus] = useState<"online" | "offline">("online");
  const [serverVersion, setServerVersion] = useState("v2.5.1");

  // Load initial data
  useEffect(() => {
    async function loadData() {
      try {
        const [
          health,
          cfg,
          q,
          pQueue,
          accs,
          profs,
          lgs,
          acctHealth,
        ] = await Promise.all([
          checkServerHealth().catch(() => ({ status: "offline" as const, version: "", target: "" })),
          fetchOTSConfig().catch(() => DEFAULT_CONFIG),
          fetchDownloadQueue().catch(() => []),
          fetchPendingQueue().catch(() => []),
          fetchAccounts().catch(() => []),
          fetchProfiles().catch(() => DEFAULT_PROFILES),
          fetchLogs({ limit: 1 }).catch(() => ({ entries: [], total: 0, has_more: false, last_id: 0 })),
          fetchAccountHealth().catch(() => null),
        ]);

        setServerStatus(health.status);
        setServerVersion(health.version);
        setConfig(cfg);
        setQueue(q);
        setPendingQueue(pQueue);
        setAccounts(accs);
        setAccountHealth(acctHealth);
        setProfiles(profs);
        setLogCount(lgs.total);
      } catch (err) {
        console.error("Initialization error", err);
      }
    }

    loadData();
  }, []);

  // Saved accounts are signed in in the background after the start, often
  // after this page already loaded. Keep refreshing the account list until
  // the backend reports that the logins are done (no F5 needed).
  const [accountsConnecting, setAccountsConnecting] = useState(true);
  // Logins that finish later (e.g. Tidal after the browser sign-in) restart
  // the refresh, so a new account shows up without reloading the page.
  const [accountsPollKey, setAccountsPollKey] = useState(0);
  const lastLoginNotice = useRef("");
  useEffect(() => {
    const latest = notifications[0];
    if (!latest || String(latest.id) === lastLoginNotice.current) return;
    if (latest.title === "Logging in..." || / Login Complete$/.test(latest.title || "")) {
      lastLoginNotice.current = String(latest.id);
      setAccountsPollKey((k) => k + 1);
    }
  }, [notifications]);
  useEffect(() => {
    let cancelled = false;
    let lastConnected = -1;
    const started = Date.now();
    const tick = async () => {
      try {
        const status = await fetchAccountLoginStatus();
        if (cancelled) return;
        if (status.connected !== lastConnected || !status.logging_in) {
          lastConnected = status.connected;
          const [accs, health] = await Promise.all([
            fetchAccounts().catch(() => null),
            fetchAccountHealth().catch(() => null),
          ]);
          if (cancelled) return;
          if (accs) setAccounts(accs);
          if (health) setAccountHealth(health);
        }
        setAccountsConnecting(status.logging_in);
        // Retries for accounts that failed at start run up to ~3 minutes.
        const keepGoing = (status.logging_in || status.retrying) && Date.now() - started < 4 * 60 * 1000;
        if (keepGoing) window.setTimeout(tick, 1500);
      } catch {
        if (cancelled) return;
        // Backend still starting: try again shortly.
        if (Date.now() - started < 60 * 1000) window.setTimeout(tick, 1500);
        else setAccountsConnecting(false);
      }
    };
    tick();
    return () => {
      cancelled = true;
    };
  }, [accountsPollKey]);

  useEffect(() => {
    async function refreshQueue() {
      try {
        const [
          q,
          pQueue,
        ] = await Promise.all([
          fetchDownloadQueue().catch(() => []),
          fetchPendingQueue().catch(() => []),
        ]);
        setQueue(q);
        setPendingQueue(pQueue);
      } catch (err) {
        console.error("Initialization error", err);
      }
    }

    refreshQueue();
  }, [notifications]);

  // Keep the queue live while it is visible: albums and playlists are
  // expanded in the background, so their tracks arrive over several seconds.
  useEffect(() => {
    if (!["search", "queue", "parsing"].includes(activeTab)) return;
    let cancelled = false;
    const tick = async () => {
      const [q, p, paused] = await Promise.all([
        fetchDownloadQueue().catch(() => null),
        fetchPendingQueue().catch(() => null),
        fetchQueuePaused().catch(() => null),
      ]);
      if (cancelled) return;
      if (q) setQueue(q);
      if (p) setPendingQueue(p);
      if (paused !== null) setDownloadsPaused(paused);
    };
    tick();
    const timer = window.setInterval(tick, 2500);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [activeTab]);

  // Parsing & Pending Action Handlers
  const handleParseUrl = async (url: string) => {
    try {
      await addToQueue(url);
    } catch (err) {
      addNotification({
        title: `Url: ${url}`,
        message: err instanceof Error ? err.message : "Could not add URL",
        status: "error",
      });
      return false;
    }
    addNotification({
      title: `Url: ${url}`,
      message: `Added to Parsing Queue`,
    });
    return true;
  };

  const handleClearCompletedJobs = async () => {
    return
  };


  const handleRemovePendingItems = async (itemIds: string[]) => {
    await removePendingItems(itemIds);
    const pending = await fetchPendingQueue();
    setPendingQueue(pending);
  };

  const handleClearAllPending = async () => {
    await clearAllPending();
    setPendingQueue([]);
  };

  const handleRefreshParsingQueue = async () => {
    const [pending] = await Promise.all([
      fetchPendingQueue(),
    ]);
    setPendingQueue(pending);
  };

  // Search dashboard handlers
  const searchSeq = useRef(0);
  const handleSearch = async (
    query: string,
    filters: CatalogSearchFilters,
    services: string[]
  ) => {
    const seq = ++searchSeq.current;
    setIsSearching(true);
    try {
      const results = await searchCatalog(query, filters, services);
      // Ignore answers to searches that were superseded by a newer one.
      if (seq !== searchSeq.current) return results;
      setSearchResults(results);
      return results;
    } catch (err) {
      if (seq !== searchSeq.current) return [];
      addNotification({
        title: "Search failed",
        message: err instanceof Error ? err.message : "The search could not be completed.",
        status: "error",
      });
      setSearchResults([]);
      return [];
    } finally {
      if (seq === searchSeq.current) setIsSearching(false);
    }
  };

  const handleQueueUrl = async (url: string, label?: string) => {
    let ok = false;
    try {
      ok = await queueUrl(url);
    } catch (err) {
      addNotification({
        title: label || url,
        message: err instanceof Error ? err.message : "Could not add to the download queue",
        status: "error",
      });
      return false;
    }
    if (ok) {
      addNotification({
        title: label || url,
        message: "Added to the download queue – download starts automatically.",
      });
      // Parsing happens in the background; refresh the queue a few times.
      [1500, 4000, 8000].forEach((ms) =>
        setTimeout(async () => {
          const [q, p] = await Promise.all([
            fetchDownloadQueue().catch(() => null),
            fetchPendingQueue().catch(() => null),
          ]);
          if (q) setQueue(q);
          if (p) setPendingQueue(p);
        }, ms)
      );
    } else {
      addNotification({
        title: label || url,
        message: "Link not recognised, or no account connected for this service.",
        status: "error",
      });
    }
    return ok;
  };

  // Queue actions
  const handlePauseToggle = async () => {
    try {
      const isPaused = await setQueuePaused(!downloadsPaused);
      setDownloadsPaused(isPaused);
      setQueue(await fetchDownloadQueue());
      return isPaused;
    } catch (err) {
      addNotification({ title: "Pause / Resume failed", message: String(err), status: "error" });
      return downloadsPaused;
    }
  };

  const handleStop = async () => {
    try {
      await stopQueue();
      setDownloadsPaused(true);
      // Workers put stopped tracks back within a moment.
      setTimeout(async () => setQueue(await fetchDownloadQueue().catch(() => queue)), 800);
    } catch (err) {
      addNotification({ title: "Stop failed", message: String(err), status: "error" });
    }
  };

  const handleOpenFolder = async () => {
    try {
      await openDownloadFolder("audio");
    } catch (err) {
      addNotification({
        title: "Could not open folder",
        message: err instanceof Error ? err.message : String(err),
        status: "error",
      });
    }
  };

  const handleRevealItem = async (localId: number) => {
    try {
      await revealQueueItem(localId);
    } catch (err) {
      addNotification({
        title: "Could not show file",
        message: err instanceof Error ? err.message : String(err),
        status: "error",
      });
    }
  };

  const handleQueueAction = async (
    local_id: number,
    action: "cancel" | "delete" | "retry"
  ) => {
    await executeQueueAction(local_id, action);
    const updatedQueue = await fetchDownloadQueue();
    setQueue(updatedQueue);
  };

  const handleBatchAction = async (
    local_ids: number[],
    action: QueueBatchAction,
    options?: any
  ) => {
    await executeQueueBatchAction(local_ids, action, options);
    const updatedQueue = await fetchDownloadQueue();
    setQueue(updatedQueue);
  };

  const handleClearCompleted = async () => {
    await clearCompletedDownloads();
    const updatedQueue = await fetchDownloadQueue();
    setQueue(updatedQueue);
  };

  const handleClearFailed = async () => {
    await clearFailedDownloads();
    const updatedQueue = await fetchDownloadQueue();
    setQueue(updatedQueue);
  };

  const handleRetryFailed = async () => {
    await retryFailedDownloads();
    const updatedQueue = await fetchDownloadQueue();
    setQueue(updatedQueue);
  };

  const handleReorder = async () => {
    return
  };

  // Accounts actions
  const handleAddAccount = async (service: string, credentials: any) => {
    const newAcc = await addAccount(service, credentials);
    const [updatedAccounts, updatedHealth] = await Promise.all([
      fetchAccounts(),
      fetchAccountHealth(),
    ]);
    setAccounts(updatedAccounts);
    setAccountHealth(updatedHealth);

    addNotification({
      title: "Account Connected",
      message: `Successfully connected ${service.toUpperCase()} worker account.`,
      status: "success",
    });
    return newAcc;
  };

  const handleRemoveAccount = async (uuid: string) => {
    const success = await removeAccount(uuid);
    const [updatedAccounts, updatedHealth] = await Promise.all([
      fetchAccounts(),
      fetchAccountHealth(),
    ]);
    setAccounts(updatedAccounts);
    setAccountHealth(updatedHealth);
    return success;
  };

  const handleRefreshAccounts = async () => {
    const [updatedAccounts, updatedHealth] = await Promise.all([
      fetchAccounts(),
      fetchAccountHealth(),
    ]);
    setAccounts(updatedAccounts);
    setAccountHealth(updatedHealth);
    return updatedAccounts;
  };

  const handleReconnectWorkers = async () => {
    const success = await reconnectAccounts();
    const [updatedAccounts, updatedHealth] = await Promise.all([
      fetchAccounts(),
      fetchAccountHealth(),
    ]);
    setAccounts(updatedAccounts);
    setAccountHealth(updatedHealth);
    return success;
  };

  // Settings actions
  const handleUpdateConfigValue = async (
    key: string,
    value: any,
  ): Promise<boolean> => {
    const ok = await updateOTSConfigValue(key, value);
    if (ok) {
      setConfig((prev) => ({ ...prev, [key]: value }));
      return true
    }
    return false
  };

  const handleSaveConfig = async () => {
    await saveOTSConfig();

    addNotification({
      title: "Configuration Saved",
      message: "OnTheSpot settings and profile parameters have been saved.",
      status: "success",
    });
    return true;
  };

  const handleResetConfig = async () => {
    const def = await resetOTSConfig();
    setConfig(def);
  };

  // Profiles actions
  const handleActivateProfile = async (profileId: string) => {
    await activateProfile(profileId);
    const profs = await fetchProfiles();
    setProfiles(profs);
    setConfig((prev) => ({ ...prev, active_download_profile: profileId }));
    return;
  };

  const handleSaveProfile = async (profile: DownloadProfile) => {
    const saved = await saveProfile(profile);
    const profs = await fetchProfiles();
    setProfiles(profs);
    return saved;
  };

  const handleDeleteProfile = async (profileId: string) => {
    const deleted = await deleteProfile(profileId);
    const profs = await fetchProfiles();
    setProfiles(profs);
    return deleted;
  };

  // Logs actions
  const handleClearLogs = async () => {
    try {
      await clearLogs();
      setLogCount(0);
    } catch (err) {
      addNotification({ title: "Could not clear the log", message: String(err), status: "error" });
    }
  };

  // Current active theme object
  const currentTheme =
    themeMode === "stone"
      ? stoneTheme
      : themeMode === "gothic"
      ? gothicTheme
      : neutralTheme;

  // Counts for navigation badges
  const activeDownloadsCount = queue.filter((i) => i.item_status === "Downloading").length;
  const waitingCount = queue.filter((i) => i.item_status === "Waiting").length;
  // Everything that is being worked on (downloading, converting, tagging …).
  const busyCount = queue.filter(
    (i) => !["Waiting", "Downloaded", "Already Exists", "Failed", "Cancelled", "Unavailable", "Deleted"].includes(i.item_status)
  ).length;
  const pendingCount = activeDownloadsCount + waitingCount;

  return (
    <Theme theme={currentTheme} mode={mode}>
      <AppShell
        height="fill"
        contentPadding={4}
        variant="elevated"
        topNav={
          <TopNav
            label="OnTheSpot Main Navigation"
            heading={
              <div className="flex items-center gap-2.5 py-1">
                <img
                  src="/onthespot-64.png?v=b0nk3rs-1"
                  alt="OnTheSpot"
                  id="app-logo"
                  className="w-8 h-8 rounded-lg shadow-xs"
                  draggable={false}
                />
                <div>
                  <div className="flex items-center gap-1.5">
                    <span className="font-semibold text-sm tracking-tight text-neutral-900 dark:text-neutral-100">
                      OnTheSpot
                    </span>
                    <Badge variant="neutral" label={serverVersion} />
                    <Badge variant="blue" label="B0NK3RS Build" id="b0nk3rs-badge" />
                  </div>
                </div>
              </div>
            }
            centerContent={
              <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-neutral-100 dark:bg-neutral-800/80 border border-neutral-200 dark:border-neutral-700/60 text-xs">
                <StatusDot
                  variant={serverStatus === "online" ? "success" : "error"}
                  label={serverStatus === "online" ? "Online" : "Offline"}
                />
                <span className="text-neutral-700 dark:text-neutral-300 font-medium">
                  {serverStatus === "online" ? "FastAPI Core Ready" : "Disconnected"}
                </span>
                {activeDownloadsCount > 0 && (
                  <>
                    <span className="text-neutral-300 dark:text-neutral-600">•</span>
                    <span className="text-brand-600 dark:text-brand-400 font-medium">
                      {activeDownloadsCount} active download{activeDownloadsCount > 1 ? "s" : ""}
                    </span>
                  </>
                )}
              </div>
            }
            endContent={
              <div className="flex items-center gap-2 invisible w-0 sm:visible sm:w-auto">
                {/* Theme Selector Group */}
                <div className="flex items-center gap-1 p-0.5 rounded-lg bg-neutral-100 dark:bg-neutral-800 border border-neutral-200 dark:border-neutral-700 text-xs">
                  <Palette className="w-3.5 h-3.5 ml-1.5 text-neutral-400" />
                  {(["neutral", "stone", "gothic"] as const).map((t) => (
                    <button
                      key={t}
                      type="button"
                      onClick={() => setThemeMode(t)}
                      className={`px-2 py-0.5 rounded text-[11px] font-medium capitalize transition cursor-pointer ${
                        themeMode === t
                          ? "bg-white dark:bg-neutral-700 text-neutral-900 dark:text-neutral-100 shadow-xs"
                          : "text-neutral-500 hover:text-neutral-800 dark:hover:text-neutral-200"
                      }`}
                    >
                      {t}
                    </button>
                  ))}
                </div>

                {/* Notification History Button in place of Queue button */}
                <Button
                  variant={notificationHistoryOpen ? "primary" : "secondary"}
                  size="sm"
                  label={`History (${historyTotal})`}
                  icon={<Bell className="w-3.5 h-3.5 text-brand-500" />}
                  onClick={() => setNotificationHistoryOpen(true)}
                  id="btn-header-notifications"
                />

                <Button
                  variant="secondary"
                  size="sm"
                  label="Quit"
                  icon={<Power className="w-3.5 h-3.5 text-red-500" />}
                  onClick={() => setQuitOpen(true)}
                  id="btn-header-quit"
                />
              </div>
            }
          />
        }
        sideNav={
          <SideNav
            collapsible={true}
          >
            <SideNavSection title="Downloader">
              <SideNavItem
                label="Search"
                icon={<Search className="w-4 h-4" />}
                isSelected={activeTab === "search"}
                onClick={() => setActiveTab("search")}
              />
              <SideNavItem
                label="Parsing & Pending"
                icon={<ListPlus className="w-4 h-4" />}
                isSelected={activeTab === "parsing"}
                onClick={() => setActiveTab("parsing")}
                endContent={
                  pendingQueue.length > 0 ? (
                    <Badge variant="warning" label={String(pendingQueue.length)} />
                  ) : undefined
                }
              />
              <SideNavItem
                label="Download Queue"
                icon={<Download className="w-4 h-4" />}
                isSelected={activeTab === "queue"}
                onClick={() => setActiveTab("queue")}
                endContent={
                  pendingCount > 0 ? (
                    <Badge variant="info" label={String(pendingCount)} />
                  ) : (
                    <span className="text-[11px] text-neutral-400 font-mono">{queue.length}</span>
                  )
                }
              />
              <SideNavItem
                label="Media Accounts"
                icon={<Users className="w-4 h-4" />}
                isSelected={activeTab === "accounts"}
                onClick={() => setActiveTab("accounts")}
                endContent={
                  <Badge variant="blue" label={String(accounts.length)} />
                }
              />
            </SideNavSection>

            <SideNavSection title="System">
              <SideNavItem
                label="Settings"
                icon={<Sliders className="w-4 h-4" />}
                isSelected={activeTab === "settings"}
                onClick={() => setActiveTab("settings")}
              />
              <SideNavItem
                label="Diagnostics"
                icon={<Activity className="w-4 h-4" />}
                isSelected={activeTab === "diagnostics"}
                onClick={() => setActiveTab("diagnostics")}
              />
              <SideNavItem
                label="Event Logs"
                icon={<Terminal className="w-4 h-4" />}
                isSelected={activeTab === "logs"}
                onClick={() => setActiveTab("logs")}
                endContent={
                  <span className="text-[11px] font-mono text-neutral-400">
                    {logCount}
                  </span>
                }
              />
            </SideNavSection>
          </SideNav>
        }
      >
        {/* Main Content View Container */}
        <div className="max-w-7xl mx-auto pb-8">
          {translocation && !translocationHidden && (
            <TranslocationNotice
              id="translocation-banner"
              command={translocation.command}
              originalPath={translocation.originalPath}
              onDismiss={() => {
                setTranslocationHidden(true);
                try {
                  sessionStorage.setItem("ots-translocation-hidden", "1");
                } catch {
                  /* hidden for this page view only */
                }
              }}
            />
          )}
          {activeTab === "search" && (
            <SearchDashboard
              connectedServices={accounts.filter((a) => a.status !== "error").map((a) => a.service)}
              accountsConnecting={accountsConnecting}
              results={searchResults}
              isSearching={isSearching}
              queueStats={{
                active: activeDownloadsCount,
                waiting: waitingCount,
                completed: queue.filter((i) => i.item_status === "Downloaded").length,
                failed: queue.filter((i) => i.item_status === "Failed").length,
              }}
              onSearch={handleSearch}
              onClearResults={() => { searchSeq.current++; setIsSearching(false); setSearchResults([]); }}
              onQueueUrl={handleQueueUrl}
              onOpenQueue={() => setActiveTab("queue")}
              downloadsPaused={downloadsPaused}
              onPauseToggle={handlePauseToggle}
              onStop={handleStop}
              onOpenFolder={handleOpenFolder}
              profiles={profiles}
              activeProfileId={config.active_download_profile || ""}
              onSelectProfile={handleActivateProfile}
              onOpenAccounts={() => setActiveTab("accounts")}
            />
          )}

          {activeTab === "parsing" && (
            <ParsingPendingQueue
              jobs={parsingJobs}
              pendingItems={pendingQueue}
              profiles={profiles}
              activeProfile={config.active_download_profile || ""}
              onChangeActiveProfile={handleActivateProfile}
              onParseUrl={handleParseUrl}
              onClearCompletedJobs={handleClearCompletedJobs}
              onRemovePendingItems={handleRemovePendingItems}
              onClearAllPending={handleClearAllPending}
              onRefresh={handleRefreshParsingQueue}
            />
          )}

          {activeTab === "queue" && (
            <DownloadQueue
              queue={queue}
              downloadsPaused={downloadsPaused}
              profiles={profiles}
              activeProfile={config.active_download_profile || ""}
              onPauseToggle={handlePauseToggle}
              onStop={handleStop}
              onOpenFolder={handleOpenFolder}
              onRevealItem={handleRevealItem}
              onActivateProfile={handleActivateProfile}
              onClearCompleted={handleClearCompleted}
              onClearFailed={handleClearFailed}
              onRetryFailed={handleRetryFailed}
              onAction={handleQueueAction}
              onBatchAction={handleBatchAction}
              onReorder={handleReorder}
            />
          )}

          {activeTab === "accounts" && (
            <AccountsManager
              accounts={accounts}
              health={accountHealth}
              onAddAccount={handleAddAccount}
              onRemoveAccount={handleRemoveAccount}
              onRefreshAccounts={handleRefreshAccounts}
              onReconnect={handleReconnectWorkers}
              onConfigureYouTubeAuthentication={configureYouTubeAuthentication}
              onUploadYouTubeCookies={uploadYouTubeCookies}
              youtubeAuthenticationMode={config.youtube_authentication_mode}
              youtubeBrowser={config.youtube_browser}
              youtubeCookieFile={config.youtube_cookie_file}
              spotifyApiConfigured={Boolean(
                config.spotify_webapi_override_client_secret_configured ||
                  (String(config.spotify_webapi_override_client_id || "").trim() &&
                    String(config.spotify_webapi_override_client_secret || "").trim())
              )}
              onOpenSpotifyApiSettings={() => {
                setSettingsFocus({ tab: "integrations", field: "spotify_webapi_override_client_id", n: Date.now() });
                setActiveTab("settings");
              }}
            />
          )}

          {activeTab === "settings" && (
            <SettingsPage
              config={config}
              profiles={profiles}
              activeProfile={config.active_download_profile || ""}
              onUpdateValue={handleUpdateConfigValue}
              onSave={handleSaveConfig}
              onReset={handleResetConfig}
              onActivateProfile={handleActivateProfile}
              onSaveProfile={handleSaveProfile}
              onDeleteProfile={handleDeleteProfile}
              focusTarget={settingsFocus}
            />
          )}

          {activeTab === "diagnostics" && (
            <DiagnosticsPanel
              wsConnected={serverStatus === "online"}
              newVersion={hasNewVersion}
              config={config}
              onSettingsImported={() => {
                void Promise.all([
                  fetchOTSConfig().catch(() => null),
                  fetchAccounts().catch(() => null),
                  fetchProfiles().catch(() => null),
                ]).then(([cfg, accs, profs]) => {
                  if (cfg) setConfig(cfg);
                  if (accs) setAccounts(accs);
                  if (profs) setProfiles(profs);
                });
              }}
            />
          )}

          {activeTab === "logs" && (
            <LogViewer onClear={handleClearLogs} onCountChange={setLogCount} />
          )}
        </div>
      </AppShell>

      {/* Floating Auto-dismiss Notification Banner Alert */}
      <NotificationBanner
        notifications={notifications}
        onDismiss={dismissNotification}
        disabled={config.disable_download_popups}
      />

      <QuitDialog
        open={quitOpen}
        onOpenChange={setQuitOpen}
        activeDownloads={busyCount}
        waitingDownloads={waitingCount}
      />

      {/* Notification Activity History Panel / Dialog */}
      <NotificationHistory
        history={history}
        total={historyTotal}
        hasMore={historyHasMore}
        onLoadMore={loadMoreHistory}
        onSearch={searchHistory}
        onClear={clearHistory}
        open={notificationHistoryOpen}
        onOpenChange={setNotificationHistoryOpen}
        hideTrigger={true}
      />
    </Theme>
  );
}
