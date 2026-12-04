// Modified for OnTheSpot-B0NK3RS-Build by B0NK3RS (2026). Changes: see docs/CHANGELOG.md
import { useCallback, useEffect, useRef, useState } from "react";
import { NotificationBannerItem } from "../types";
import { clearHistoryOnServer, fetchHistory, getTargetBackendUrl, saveHistory } from "./api";

const HISTORY_PAGE_SIZE = 100;

const HISTORY_STORAGE_KEY = "ots-notification-history";

// Global dispatch helper to trigger notifications from anywhere in the app
export function notify(item: {
  title: string;
  message: string;
  status?: "Completed" | "Failed" | "Cancelled" | "Downloading" | "success" | "warning" | "error" | "info" | string;
  thumbnail?: string;
  url?: string;
  id?: string;
}) {
  if (typeof window === "undefined") return;
  const notif: NotificationBannerItem = {
    id: item.id || `notif-${Date.now()}-${Math.random().toString(36).substring(2, 7)}`,
    title: item.title,
    message: item.message,
    status: item.status || "info",
    thumbnail: item.thumbnail,
    url: item.url,
    timestamp: new Date(),
  };
  window.dispatchEvent(new CustomEvent("ots:notification", { detail: notif }));
}

export function useNotifications(userId?: string) {
  const [notifications, setNotifications] = useState<NotificationBannerItem[]>([]);
  // History lives in the backend (unlimited, SQLite); this is the loaded part.
  const [history, setHistory] = useState<Array<NotificationBannerItem & { seq?: number }>>([]);
  const [historyTotal, setHistoryTotal] = useState(0);
  const [historyHasMore, setHistoryHasMore] = useState(false);
  const [historyQuery, setHistoryQuery] = useState("");
  const pendingSave = useRef<Map<string, NotificationBannerItem>>(new Map());
  const saveTimer = useRef<number | null>(null);
  const knownIds = useRef<Set<string>>(new Set());

  const flushHistory = useCallback(() => {
    saveTimer.current = null;
    const batch = Array.from(pendingSave.current.values());
    pendingSave.current.clear();
    saveHistory(batch).catch(() => {
      // Backend not reachable: keep them for the next attempt.
      batch.forEach((n) => pendingSave.current.set(String(n.id), n));
    });
  }, []);

  const loadHistory = useCallback(async (query: string, before?: number) => {
    try {
      const page = await fetchHistory({ limit: HISTORY_PAGE_SIZE, before, q: query });
      setHistory((prev) => (before ? [...prev, ...page.items] : page.items));
      setHistoryTotal(page.total);
      setHistoryHasMore(page.has_more);
      page.items.forEach((n) => knownIds.current.add(String(n.id)));
    } catch {
      // backend offline; history stays as it is
    }
  }, []);

  // First load. A history from older versions (browser storage, max 100
  // entries) is moved to the backend once.
  useEffect(() => {
    (async () => {
      try {
        const stored = localStorage.getItem(HISTORY_STORAGE_KEY);
        if (stored) {
          const old: NotificationBannerItem[] = JSON.parse(stored);
          await saveHistory([...old].reverse());
          localStorage.removeItem(HISTORY_STORAGE_KEY);
        }
      } catch {
        // nothing to migrate or storage unavailable
      }
      loadHistory("");
    })();
  }, [loadHistory]);

  const loadMoreHistory = useCallback(() => {
    const oldest = history[history.length - 1];
    if (!historyHasMore || !oldest?.seq) return;
    loadHistory(historyQuery, oldest.seq);
  }, [history, historyHasMore, historyQuery, loadHistory]);

  const searchHistory = useCallback(
    (query: string) => {
      setHistoryQuery(query);
      loadHistory(query);
    },
    [loadHistory]
  );
  const [lastStatusChange, setLastStatusChange] = useState(0);

  // Helper to add a notification to both active banner list and history
  const addNotification = useCallback((item: Partial<NotificationBannerItem> & { title: string; message: string }) => {
    const newNotif: NotificationBannerItem = {
      id: item.id || `notif-${Date.now()}-${Math.random().toString(36).substring(2, 7)}`,
      title: item.title,
      message: item.message,
      status: item.status || "info",
      thumbnail: item.thumbnail,
      url: item.url,
      timestamp: item.timestamp || new Date(),
    };

    // Add to active banners (limited to recent)
    setNotifications((prev) => {
      // If already present with same id, replace it
      if (prev.some((n) => n.id === newNotif.id)) {
        return prev.map((n) => (n.id === newNotif.id ? newNotif : n));
      }
      return [newNotif, ...prev].slice(0, 5);
    });

    // Record in the (unlimited) history: show it right away, save in batches.
    const key = String(newNotif.id);
    setHistory((prev) => [newNotif, ...prev.filter((n) => String(n.id) !== key)]);
    if (!knownIds.current.has(key)) {
      knownIds.current.add(key);
      setHistoryTotal((t) => t + 1);
    }
    pendingSave.current.set(key, newNotif);
    if (saveTimer.current === null) {
      saveTimer.current = window.setTimeout(flushHistory, 800);
    }

    setLastStatusChange(Date.now());
  }, [flushHistory]);

  // Listen to in-app custom event
  useEffect(() => {
    const handleCustomEvent = (e: Event) => {
      const customEvent = e as CustomEvent<NotificationBannerItem>;
      if (customEvent.detail) {
        addNotification(customEvent.detail);
      }
    };

    window.addEventListener("ots:notification", handleCustomEvent);
    return () => {
      window.removeEventListener("ots:notification", handleCustomEvent);
    };
  }, [addNotification]);

  // Connect to FastAPI SSE endpoint if configured
  useEffect(() => {
    const targetUrl = getTargetBackendUrl();
    if (!targetUrl || !userId) return;

    let eventSource: EventSource | null = null;
    try {
      eventSource = new EventSource(`${targetUrl}/api/sse/${userId}`);

      eventSource.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          const eventType = data.type;
          const eventData = data.event || null;

          if (eventType === "Notification" && eventData) {
            addNotification({
              id: eventData.id || `sse-${Date.now()}`,
              title: eventData.title || "System Alert",
              message: eventData.message || "",
              url: eventData.url || "",
              status: eventData.status || "info",
            });
          } else if (eventType === "STATUS_CHANGE" && eventData) {
            addNotification({
              id: eventData.local_id || `sse-status-${Date.now()}`,
              title: eventData.name || "Download Update",
              message: `Status: ${eventData.item_status || "Updated"}`,
              status: eventData.item_status || "Downloading",
              thumbnail: eventData.thumbnail || "",
              url: eventData.url || "",
            });
          }
        } catch (error) {
          console.error("Failed to parse SSE notification:", error);
        }
      };

      eventSource.onerror = () => {
        // Handled silently - EventSource will reconnect automatically
      };
    } catch {
      // Fallback
    }

    return () => {
      if (eventSource) {
        eventSource.close();
      }
    };
  }, [userId, addNotification]);

  const dismissNotification = useCallback((id: string) => {
    setNotifications((prev) => prev.filter((n) => n.id !== id));
  }, []);

  const clearHistory = useCallback(async () => {
    pendingSave.current.clear();
    knownIds.current.clear();
    setHistory([]);
    setHistoryTotal(0);
    setHistoryHasMore(false);
    try {
      await clearHistoryOnServer();
      localStorage.removeItem(HISTORY_STORAGE_KEY);
    } catch {
      // backend or storage unavailable
    }
  }, []);

  return {
    notifications,
    history,
    historyTotal,
    historyHasMore,
    loadMoreHistory,
    searchHistory,
    addNotification,
    dismissNotification,
    clearHistory,
    lastStatusChange,
  };
}
