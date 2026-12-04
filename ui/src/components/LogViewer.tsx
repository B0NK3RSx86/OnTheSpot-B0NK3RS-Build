// Modified for OnTheSpot-B0NK3RS-Build by B0NK3RS (2026). Changes: see docs/CHANGELOG.md
import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { IconButton } from "@astryxdesign/core/IconButton";
import { SegmentedControl, SegmentedControlItem } from "@astryxdesign/core/SegmentedControl";
import { TextInput } from "@astryxdesign/core/TextInput";
import { ArrowDownToLine, Check, Copy, Download, History, Loader2, Search, Terminal, Trash2 } from "lucide-react";
import React, { useCallback, useEffect, useRef, useState } from "react";
import { fetchLogs, logDownloadUrl } from "../lib/api";
import { LogEntry } from "../types";
import { PageHeader } from "./PageHeader";

const PAGE_SIZE = 500;
const LIVE_INTERVAL_MS = 3000;

interface LogViewerProps {
  onClear: () => Promise<void>;
  /** Total number of log entries (shown in the sidebar). */
  onCountChange?: (total: number) => void;
}

/**
 * Complete application log, page by page. The newest entries load first;
 * older ones load on demand (button or scrolling to the top). New entries
 * are appended live while the page is open. Filtering happens on the server,
 * so it covers the whole log, not only the loaded part.
 */
export const LogViewer: React.FC<LogViewerProps> = ({ onClear, onCountChange }) => {
  const [levelFilter, setLevelFilter] = useState<string>("ALL");
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [entries, setEntries] = useState<LogEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(false);
  const [loadingOlder, setLoadingOlder] = useState(false);
  const [copied, setCopied] = useState(false);
  const [atBottom, setAtBottom] = useState(true);
  const containerRef = useRef<HTMLDivElement>(null);
  const lastIdRef = useRef(0);
  const scrollToBottomRef = useRef(true);

  // Debounce the search box.
  useEffect(() => {
    const timer = window.setTimeout(() => setQuery(search), 300);
    return () => window.clearTimeout(timer);
  }, [search]);

  const loadNewest = useCallback(async () => {
    setLoading(true);
    try {
      const page = await fetchLogs({ limit: PAGE_SIZE, level: levelFilter, q: query });
      setEntries(page.entries);
      setTotal(page.total);
      setHasMore(page.has_more);
      lastIdRef.current = page.last_id;
      scrollToBottomRef.current = true;
      if (levelFilter === "ALL" && !query) onCountChange?.(page.total);
    } catch {
      setEntries([]);
    } finally {
      setLoading(false);
    }
  }, [levelFilter, query, onCountChange]);

  useEffect(() => {
    loadNewest();
  }, [loadNewest]);

  // Live tail: append entries written since the last fetch.
  useEffect(() => {
    const timer = window.setInterval(async () => {
      try {
        const page = await fetchLogs({ after: lastIdRef.current, limit: 2000, level: levelFilter, q: query });
        if (page.last_id < lastIdRef.current) {
          // The log was cleared or rotated.
          loadNewest();
          return;
        }
        lastIdRef.current = page.last_id;
        setTotal(page.total);
        if (levelFilter === "ALL" && !query) onCountChange?.(page.total);
        if (page.entries.length) {
          const el = containerRef.current;
          scrollToBottomRef.current = !el || el.scrollHeight - el.scrollTop - el.clientHeight < 40;
          setEntries((prev) => [...prev, ...page.entries]);
        }
      } catch {
        // backend busy or restarting; try again next tick
      }
    }, LIVE_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [levelFilter, query, loadNewest, onCountChange]);

  const loadOlder = useCallback(async () => {
    if (!hasMore || loadingOlder || entries.length === 0) return;
    setLoadingOlder(true);
    const el = containerRef.current;
    const previousHeight = el?.scrollHeight ?? 0;
    try {
      const page = await fetchLogs({
        before: Number(entries[0].id),
        limit: PAGE_SIZE,
        level: levelFilter,
        q: query,
      });
      scrollToBottomRef.current = false;
      setEntries((prev) => [...page.entries, ...prev]);
      setHasMore(page.has_more);
      // Keep the view on the same line after older entries were added above.
      requestAnimationFrame(() => {
        if (el) el.scrollTop = el.scrollHeight - previousHeight + el.scrollTop;
      });
    } finally {
      setLoadingOlder(false);
    }
  }, [entries, hasMore, loadingOlder, levelFilter, query]);

  useEffect(() => {
    const el = containerRef.current;
    if (el && scrollToBottomRef.current) el.scrollTop = el.scrollHeight;
  }, [entries]);

  const handleScroll = () => {
    const el = containerRef.current;
    if (!el) return;
    setAtBottom(el.scrollHeight - el.scrollTop - el.clientHeight < 40);
    if (el.scrollTop < 60) loadOlder();
  };

  const handleCopyLogs = async () => {
    const text = entries.map((l) => `[${l.timestamp}] [${l.level}] ${l.message}`).join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // clipboard not available
    }
  };

  const handleClear = async () => {
    await onClear();
    loadNewest();
  };

  const getLevelBadge = (level: string) => {
    switch (level) {
      case "ERROR":
      case "CRITICAL":
        return <Badge variant="error" label="Error" />;
      case "WARNING":
        return <Badge variant="warning" label="Warn" />;
      default:
        return <Badge variant="neutral" label="Info" />;
    }
  };

  const filtered = levelFilter !== "ALL" || query.trim() !== "";

  return (
    <div className="space-y-5" id="logs-view">
      <PageHeader
        id="logs-page-header"
        icon={<Terminal className="w-5 h-5" />}
        title="Live Event Logs & Telemetry"
        badge={{
          label: filtered ? `${total} matching` : `${total} Events`,
          variant: "neutral",
        }}
        description="Complete log of this session. Newest entries load first; scroll up to load older ones. Filters search the whole log."
        actions={
          <div className="flex items-center gap-2 flex-wrap">
            <Button
              variant="secondary"
              size="sm"
              label={copied ? "Copied!" : "Copy shown"}
              icon={copied ? <Check className="w-3.5 h-3.5 text-green-500" /> : <Copy className="w-3.5 h-3.5" />}
              onClick={handleCopyLogs}
            />
            <a
              href={logDownloadUrl()}
              download
              className="inline-flex items-center gap-1.5 h-8 px-3 rounded-md border border-neutral-200 dark:border-neutral-700 text-xs font-medium text-neutral-700 dark:text-neutral-200 hover:bg-neutral-50 dark:hover:bg-neutral-800 transition"
            >
              <Download className="w-3.5 h-3.5" />
              Download full log
            </a>
            <IconButton
              label="Clear all logs"
              icon={<Trash2 className="w-3.5 h-3.5 text-red-500" />}
              variant="ghost"
              size="sm"
              onClick={handleClear}
            />
          </div>
        }
        bottomContent={
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div className="w-full md:w-72">
              <TextInput
                label="Search log messages"
                isLabelHidden={true}
                placeholder="Search the whole log..."
                value={search}
                onChange={(val) => setSearch(val)}
                hasClear={true}
                size="sm"
                startIcon={<Search className="w-3.5 h-3.5 text-neutral-400" />}
              />
            </div>

            <div className="flex items-center gap-2">
              <span className="text-xs font-medium text-neutral-500">Level:</span>
              <SegmentedControl label="Log level filter" value={levelFilter} onChange={(lvl) => setLevelFilter(lvl)} size="sm">
                <SegmentedControlItem value="ALL" label="All Levels" />
                <SegmentedControlItem value="INFO" label="Info" />
                <SegmentedControlItem value="WARNING" label="Warn" />
                <SegmentedControlItem value="ERROR" label="Error" />
              </SegmentedControl>
            </div>
          </div>
        }
      />

      <Card padding={0} elevation="low" id="terminal-card">
        <div className="relative">
          <div
            ref={containerRef}
            onScroll={handleScroll}
            className="h-[560px] overflow-y-auto p-4 space-y-1.5 bg-neutral-950 text-neutral-100 font-mono text-xs rounded-xl"
          >
            {hasMore && (
              <div className="flex justify-center pb-2">
                <button
                  type="button"
                  onClick={loadOlder}
                  disabled={loadingOlder}
                  className="inline-flex items-center gap-1.5 rounded-md border border-neutral-700 px-3 py-1 text-[11px] text-neutral-300 hover:bg-neutral-900 cursor-pointer disabled:opacity-50"
                >
                  {loadingOlder ? <Loader2 className="w-3 h-3 animate-spin" /> : <History className="w-3 h-3" />}
                  Load older entries ({total - entries.length} more)
                </button>
              </div>
            )}
            {loading && entries.length === 0 ? (
              <div className="h-full flex items-center justify-center text-neutral-500 text-xs gap-2">
                <Loader2 className="w-3.5 h-3.5 animate-spin" /> Loading log…
              </div>
            ) : entries.length === 0 ? (
              <div className="h-full flex items-center justify-center text-neutral-500 text-xs">
                No log messages match the current filter criteria.
              </div>
            ) : (
              entries.map((log) => (
                <div key={log.id} className="flex items-start gap-2.5 hover:bg-neutral-900/60 p-1 rounded transition">
                  <span className="text-neutral-500 text-[11px] shrink-0 select-none">{log.timestamp}</span>
                  <div className="shrink-0">{getLevelBadge(log.level)}</div>
                  <span
                    className={`break-all whitespace-pre-wrap leading-relaxed ${
                      log.level === "ERROR" || log.level === "CRITICAL"
                        ? "text-red-400"
                        : log.level === "WARNING"
                        ? "text-amber-400"
                        : "text-neutral-300"
                    }`}
                  >
                    {log.message}
                  </span>
                </div>
              ))
            )}
          </div>
          {!atBottom && (
            <button
              type="button"
              onClick={() => {
                const el = containerRef.current;
                if (el) el.scrollTop = el.scrollHeight;
              }}
              className="absolute bottom-3 right-4 inline-flex items-center gap-1.5 rounded-full bg-neutral-800 border border-neutral-700 px-3 py-1 text-[11px] text-neutral-200 shadow cursor-pointer"
            >
              <ArrowDownToLine className="w-3 h-3" /> Latest
            </button>
          )}
        </div>
      </Card>
    </div>
  );
};
