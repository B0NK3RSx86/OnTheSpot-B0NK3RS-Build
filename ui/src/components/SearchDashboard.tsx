// Modified for OnTheSpot-B0NK3RS-Build by B0NK3RS (2026). Changes: see docs/CHANGELOG.md
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { Divider } from "@astryxdesign/core/Divider";
import { EmptyState } from "@astryxdesign/core/EmptyState";
import { SegmentedControl, SegmentedControlItem } from "@astryxdesign/core/SegmentedControl";
import { Text } from "@astryxdesign/core/Text";
import { TextInput } from "@astryxdesign/core/TextInput";
import {
  AlertTriangle,
  CheckCircle2,
  Disc3,
  Download,
  Link2,
  ListMusic,
  Loader2,
  Mic2,
  Music2,
  Radio,
  Search,
  Sparkles,
  XCircle,
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  FolderOpen,
  Pause,
  Play,
  StopCircle,
} from "lucide-react";
import React, { useEffect, useMemo, useRef, useState } from "react";
import type { CatalogSearchFilters } from "../lib/api";
import { fetchPreviewUrl } from "../lib/api";
import { getServiceInfo } from "../lib/catalogServices";
import { SearchResultItem } from "../types";
import { SectionHeader } from "./SectionHeader";
import { FormatPicker } from "./FormatPicker";
import { DownloadProfile } from "../types";

/** Services whose catalogue the backend can search. */
const SEARCHABLE_SERVICES = new Set([
  "spotify",
  "deezer",
  "tidal",
  "apple_music",
  "qobuz",
  "soundcloud",
  "bandcamp",
  "youtube_music",
  "crunchyroll",
]);

/** Service id → icon file in /public/service-icons. */
const SERVICE_ICON: Record<string, string> = {
  spotify: "spotify.png",
  deezer: "deezer.png",
  tidal: "tidal.png",
  qobuz: "qobuz.png",
  soundcloud: "soundcloud.png",
  bandcamp: "bandcamp.png",
  youtube_music: "youtube_music.png",
  youtube: "youtube_music.png",
  apple_music: "apple_music.png",
  crunchyroll: "crunchyroll.png",
  generic: "generic.png",
};

/** Seconds → "m:ss" (minutes keep counting past 60, e.g. "74:05"). */
export function formatDuration(seconds?: number | null): string {
  if (!seconds || seconds <= 0 || !Number.isFinite(seconds)) return "";
  const total = Math.round(seconds);
  const minutes = Math.floor(total / 60);
  const secs = total % 60;
  return `${minutes}:${String(secs).padStart(2, "0")}`;
}

const URL_PATTERN = /https?:\/\/[^\s<>"']+/gi;

type TypeFilter = "all" | "tracks" | "albums" | "playlists" | "artists" | "podcasts";

const FILTER_KEYS: Array<keyof CatalogSearchFilters> = [
  "tracks",
  "albums",
  "playlists",
  "artists",
  "podcasts",
  "movies",
];

function buildFilters(type: TypeFilter): CatalogSearchFilters {
  if (type === "all") return {};
  const filters: CatalogSearchFilters = {};
  for (const key of FILTER_KEYS) filters[key] = key === type;
  return filters;
}

export function extractUrls(text: string): string[] {
  return Array.from(new Set(text.match(URL_PATTERN) ?? [])).map((u) => u.replace(/[),.;]+$/, ""));
}

/** True when the text consists of nothing but one or more links. */
function isOnlyUrls(text: string): boolean {
  const trimmed = text.trim();
  if (!trimmed) return false;
  return trimmed.replace(URL_PATTERN, "").trim() === "";
}

function normalizeServiceId(service: string): string {
  const s = service.toLowerCase().replace(/-/g, "_");
  return s === "applemusic" ? "apple_music" : s;
}

/** Spotify encodes album year/track count and genres into the display name. */
function prettifyResult(item: SearchResultItem) {
  let name = item.name.trim();
  let year: string | undefined;
  let tracks: string | undefined;
  let explicit = Boolean(item.explicit);

  const meta = name.match(/^\[Y:([^\]]*)\]\s*\[T:([^\]]*)\]\s*/);
  if (meta) {
    year = meta[1] !== "?" ? meta[1] : undefined;
    tracks = meta[2] !== "?" ? meta[2] : undefined;
    name = name.slice(meta[0].length);
  }
  if (name.startsWith("🅴")) {
    explicit = true;
    name = name.slice(2).trim();
  }
  let genres: string | undefined;
  const genreSplit = name.split("  |  GENRES: ");
  if (genreSplit.length > 1) {
    name = genreSplit[0];
    genres = genreSplit[1].replace(/\//g, " · ");
  }
  return { name, year, tracks, explicit, genres };
}

const TYPE_LABELS: Record<string, string> = {
  track: "Track",
  album: "Album",
  playlist: "Playlist",
  artist: "Artist",
  podcast: "Podcast",
  podcast_episode: "Episode",
  episode: "Episode",
  show: "Show",
  movie: "Movie",
};

const TYPE_ICONS: Record<string, React.ReactNode> = {
  track: <Music2 className="w-3 h-3" />,
  album: <Disc3 className="w-3 h-3" />,
  playlist: <ListMusic className="w-3 h-3" />,
  artist: <Mic2 className="w-3 h-3" />,
  podcast: <Radio className="w-3 h-3" />,
  podcast_episode: <Radio className="w-3 h-3" />,
  episode: <Radio className="w-3 h-3" />,
  show: <Radio className="w-3 h-3" />,
};

/** Item types that get a play button for a 30-second preview. */
const PREVIEWABLE = new Set(["track", "podcast_episode", "episode"]);

type LinkStatus = "sending" | "queued" | "failed";

interface LinkActivity {
  id: number;
  url: string;
  status: LinkStatus;
  message?: string;
}

export interface QueueStats {
  active: number;
  waiting: number;
  completed: number;
  failed: number;
}

interface SearchDashboardProps {
  connectedServices: string[];
  results: SearchResultItem[];
  isSearching: boolean;
  queueStats: QueueStats;
  onSearch: (query: string, filters: CatalogSearchFilters, services: string[]) => Promise<SearchResultItem[]>;
  onClearResults: () => void;
  /** Sends a link to the backend; resolves true when it was accepted. */
  onQueueUrl: (url: string, label?: string) => Promise<boolean>;
  onOpenQueue: () => void;
  onOpenAccounts: () => void;
  downloadsPaused: boolean;
  /** Saved accounts are still being signed in after the start. */
  accountsConnecting?: boolean;
  onPauseToggle: () => Promise<boolean>;
  onStop: () => Promise<void>;
  onOpenFolder: () => Promise<void>;
  profiles: DownloadProfile[];
  activeProfileId: string;
  onSelectProfile: (profileId: string) => void | Promise<void>;
}

type SortKey = "relevance" | "name" | "artist" | "type" | "service" | "duration";
type SortDir = "asc" | "desc";

const SORT_OPTIONS: Array<{ value: string; label: string }> = [
  { value: "relevance:asc", label: "Relevance" },
  { value: "name:asc", label: "Title A–Z" },
  { value: "name:desc", label: "Title Z–A" },
  { value: "artist:asc", label: "Artist A–Z" },
  { value: "artist:desc", label: "Artist Z–A" },
  { value: "type:asc", label: "Type A–Z" },
  { value: "type:desc", label: "Type Z–A" },
  { value: "service:asc", label: "Service A–Z" },
  { value: "service:desc", label: "Service Z–A" },
  { value: "duration:asc", label: "Duration (shortest first)" },
  { value: "duration:desc", label: "Duration (longest first)" },
];

const collator = new Intl.Collator(undefined, { sensitivity: "base", numeric: true });

let activityCounter = 0;

export const SearchDashboard: React.FC<SearchDashboardProps> = ({
  connectedServices,
  results,
  isSearching,
  queueStats,
  onSearch,
  onClearResults,
  onQueueUrl,
  onOpenQueue,
  onOpenAccounts,
  downloadsPaused,
  accountsConnecting = false,
  onPauseToggle,
  onStop,
  onOpenFolder,
  profiles,
  activeProfileId,
  onSelectProfile,
}) => {
  // ---- Preview player: one shared <audio>, one preview at a time ----------
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [previewId, setPreviewId] = useState<string | null>(null);
  const [previewState, setPreviewState] = useState<"loading" | "playing" | "paused">("paused");
  const [previewProgress, setPreviewProgress] = useState(0);
  const [previewErrors, setPreviewErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    const audio = new Audio();
    audio.preload = "none";
    audioRef.current = audio;
    const onTime = () => setPreviewProgress(audio.duration ? audio.currentTime / audio.duration : 0);
    const onEnded = () => {
      setPreviewState("paused");
      setPreviewId(null);
      setPreviewProgress(0);
    };
    audio.addEventListener("timeupdate", onTime);
    audio.addEventListener("ended", onEnded);
    return () => {
      audio.pause();
      audio.removeEventListener("timeupdate", onTime);
      audio.removeEventListener("ended", onEnded);
      audio.src = "";
    };
  }, []);

  // A new search stops the current preview.
  useEffect(() => {
    audioRef.current?.pause();
    setPreviewId(null);
    setPreviewState("paused");
    setPreviewProgress(0);
  }, [results]);

  const togglePreview = async (item: SearchResultItem, title: string) => {
    const audio = audioRef.current;
    if (!audio) return;
    if (previewId === item.id) {
      if (previewState === "playing") {
        audio.pause();
        setPreviewState("paused");
      } else if (previewState === "paused") {
        await audio.play().catch(() => undefined);
        setPreviewState("playing");
      }
      return;
    }
    audio.pause();
    setPreviewId(item.id);
    setPreviewState("loading");
    setPreviewProgress(0);
    try {
      const url = await fetchPreviewUrl({ ...item, name: title });
      audio.src = url;
      await audio.play();
      setPreviewState("playing");
    } catch (err) {
      setPreviewErrors((prev) => ({
        ...prev,
        [item.id]: err instanceof Error && err.message && !err.message.includes("play()") ? err.message : "No preview available",
      }));
      setPreviewId(null);
      setPreviewState("paused");
    }
  };

  const [sortKey, setSortKey] = useState<SortKey>("relevance");
  const [sortDir, setSortDir] = useState<SortDir>("asc");

  const sortedResults = useMemo(() => {
    if (sortKey === "relevance") return results;
    const value = (item: SearchResultItem): string | number | null => {
      switch (sortKey) {
        case "name":
          return prettifyResult(item).name;
        case "artist":
          return item.artist || "";
        case "type":
          return TYPE_LABELS[item.item_type] ?? item.item_type;
        case "service":
          return getServiceInfo(item.item_service).name;
        case "duration":
          return item.duration_seconds ?? null;
        default:
          return null;
      }
    };
    const factor = sortDir === "asc" ? 1 : -1;
    return results
      .map((item, index) => ({ item, index, v: value(item) }))
      .sort((a, b) => {
        // Entries without a value (e.g. albums without a duration) always go last.
        if (a.v === null || a.v === "") return b.v === null || b.v === "" ? a.index - b.index : 1;
        if (b.v === null || b.v === "") return -1;
        const cmp =
          typeof a.v === "number" && typeof b.v === "number" ? a.v - b.v : collator.compare(String(a.v), String(b.v));
        return cmp !== 0 ? cmp * factor : a.index - b.index;
      })
      .map((entry) => entry.item);
  }, [results, sortKey, sortDir]);

  // Header click: ascending → descending → back to relevance.
  const toggleSort = (key: SortKey) => {
    if (sortKey !== key) {
      setSortKey(key);
      setSortDir("asc");
    } else if (sortDir === "asc") {
      setSortDir("desc");
    } else {
      setSortKey("relevance");
      setSortDir("asc");
    }
  };

  const sortIcon = (key: SortKey) =>
    sortKey !== key ? (
      <ArrowUpDown className="w-3 h-3 opacity-40" />
    ) : sortDir === "asc" ? (
      <ArrowUp className="w-3 h-3" />
    ) : (
      <ArrowDown className="w-3 h-3" />
    );

  const sortHeader = (key: SortKey, label: string, align: "left" | "center" | "right" = "left") => (
    <button
      type="button"
      onClick={() => toggleSort(key)}
      aria-label={`Sort by ${label}`}
      className={`inline-flex items-center gap-1 uppercase tracking-wide cursor-pointer hover:text-neutral-800 dark:hover:text-neutral-200 transition ${
        sortKey === key ? "text-neutral-800 dark:text-neutral-200" : ""
      } ${align === "center" ? "justify-center" : align === "right" ? "justify-end" : ""}`}
    >
      {label}
      {sortIcon(key)}
    </button>
  );

  const [query, setQuery] = useState("");
  const [lastQuery, setLastQuery] = useState("");
  const [selectedType, setSelectedType] = useState<TypeFilter>("all");
  const [selectedServices, setSelectedServices] = useState<string[]>([]);
  const [itemState, setItemState] = useState<Record<string, "sending" | "queued" | "failed">>({});
  const [linkActivity, setLinkActivity] = useState<LinkActivity[]>([]);

  const searchableServices = useMemo(
    () =>
      Array.from(new Set(connectedServices.map(normalizeServiceId))).filter((s) =>
        SEARCHABLE_SERVICES.has(s)
      ),
    [connectedServices]
  );
  const hasAccounts = connectedServices.length > 0;

  const runSearch = (text: string, type: TypeFilter, services: string[]) => {
    const trimmed = text.trim();
    if (!trimmed) {
      onClearResults();
      setLastQuery("");
      return;
    }
    setLastQuery(trimmed);
    onSearch(trimmed, buildFilters(type), services);
  };

  const queueLinks = async (urls: string[]) => {
    const entries: LinkActivity[] = urls.map((url) => ({
      id: ++activityCounter,
      url,
      status: "sending",
    }));
    setLinkActivity((prev) => [...entries.reverse(), ...prev].slice(0, 8));
    await Promise.all(
      entries.map(async (entry) => {
        let status: LinkStatus = "failed";
        let message: string | undefined;
        try {
          const ok = await onQueueUrl(entry.url);
          status = ok ? "queued" : "failed";
          if (!ok) message = "Link not recognised, or no account connected for this service.";
        } catch (err) {
          message = err instanceof Error ? err.message : "Could not add link.";
        }
        setLinkActivity((prev) =>
          prev.map((a) => (a.id === entry.id ? { ...a, status, message } : a))
        );
      })
    );
  };

  const handleSubmit = (e?: React.FormEvent) => {
    e?.preventDefault();
    if (isOnlyUrls(query)) {
      const urls = extractUrls(query);
      setQuery("");
      queueLinks(urls);
      return;
    }
    runSearch(query, selectedType, selectedServices);
  };

  // A link pasted into the search bar goes straight to the download queue.
  const handlePaste = (e: React.ClipboardEvent) => {
    const text = e.clipboardData.getData("text");
    if (!isOnlyUrls(text)) return;
    e.preventDefault();
    setQuery("");
    queueLinks(extractUrls(text));
  };

  const handleTypeChange = (value: string) => {
    const type = value as TypeFilter;
    setSelectedType(type);
    if (lastQuery) runSearch(lastQuery, type, selectedServices);
  };

  const toggleService = (serviceId: string) => {
    const updated = selectedServices.includes(serviceId)
      ? selectedServices.filter((s) => s !== serviceId)
      : [...selectedServices, serviceId];
    setSelectedServices(updated);
    if (lastQuery) runSearch(lastQuery, selectedType, updated);
  };

  const handleQueueItem = async (item: SearchResultItem) => {
    setItemState((prev) => ({ ...prev, [item.id]: "sending" }));
    let ok = false;
    try {
      ok = await onQueueUrl(item.url, prettifyResult(item).name);
    } catch {
      ok = false;
    }
    setItemState((prev) => ({ ...prev, [item.id]: ok ? "queued" : "failed" }));
  };

  const totalInQueue = queueStats.active + queueStats.waiting;

  return (
    <div className="space-y-5" id="search-dashboard">
      {accountsConnecting && (
        <Card padding={4} elevation="low" id="search-accounts-connecting">
          <div className="flex items-center gap-3">
            <Loader2 className="w-5 h-5 animate-spin text-neutral-400 shrink-0" />
            <div>
              <Text as="p" type="body" weight="semibold" color="primary">
                Connecting your accounts…
              </Text>
              <Text as="p" type="supporting" color="secondary">
                Saved accounts are signed in one after another. They appear here automatically.
              </Text>
            </div>
          </div>
        </Card>
      )}

      {!hasAccounts && !accountsConnecting && (
        <Card padding={4} elevation="low" id="search-no-accounts">
          <div className="flex flex-col sm:flex-row sm:items-center gap-3 justify-between">
            <div className="flex items-start gap-3">
              <AlertTriangle className="w-5 h-5 text-amber-500 shrink-0 mt-0.5" />
              <div>
                <Text as="p" type="body" weight="semibold" color="primary">
                  No service connected yet
                </Text>
                <Text as="p" type="supporting" color="secondary">
                  Search and downloads need at least one connected account (Spotify, Deezer, Tidal, Qobuz …).
                </Text>
              </div>
            </div>
            <Button variant="primary" size="sm" label="Connect account" onClick={onOpenAccounts} />
          </div>
        </Card>
      )}

      {/* Search bar */}
      <Card padding={4} elevation="low" id="search-bar-card">
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center">
            <div className="flex-1" onPaste={handlePaste}>
              <TextInput
                label="Search or paste a link"
                isLabelHidden={true}
                placeholder="Song, artist, album, playlist … or paste a link to download it right away"
                value={query}
                onChange={(val) => setQuery(val)}
                hasClear={true}
                hasAutoFocus={true}
                size="md"
                startIcon={
                  isOnlyUrls(query) ? (
                    <Link2 className="w-4 h-4 text-brand-500" />
                  ) : (
                    <Search className="w-4 h-4 text-neutral-400" />
                  )
                }
              />
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <Button
                type="submit"
                variant="primary"
                size="md"
                label={isOnlyUrls(query) ? "Download link" : "Search"}
                icon={isOnlyUrls(query) ? <Download className="w-4 h-4" /> : <Search className="w-4 h-4" />}
                isLoading={isSearching}
                isDisabled={!query.trim()}
                id="btn-search-execute"
              />
            </div>
          </div>

          <Divider variant="subtle" />

          <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-3 pt-0.5">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-xs font-medium text-neutral-500">Type:</span>
              <SegmentedControl label="Media type filter" value={selectedType} onChange={handleTypeChange} size="sm">
                <SegmentedControlItem value="all" label="All" icon={<Sparkles className="w-3.5 h-3.5" />} />
                <SegmentedControlItem value="tracks" label="Tracks" icon={<Music2 className="w-3.5 h-3.5" />} />
                <SegmentedControlItem value="artists" label="Artists" icon={<Mic2 className="w-3.5 h-3.5" />} />
                <SegmentedControlItem value="albums" label="Albums" icon={<Disc3 className="w-3.5 h-3.5" />} />
                <SegmentedControlItem value="playlists" label="Playlists" icon={<ListMusic className="w-3.5 h-3.5" />} />
                <SegmentedControlItem value="podcasts" label="Podcasts" icon={<Radio className="w-3.5 h-3.5" />} />
              </SegmentedControl>
            </div>

            {searchableServices.length > 0 && (
              <div className="flex items-center gap-1.5 flex-wrap">
                <span className="text-xs font-medium text-neutral-500 mr-1">Connected Services:</span>
                {searchableServices.map((id) => {
                  const srv = getServiceInfo(id);
                  const isSelected = selectedServices.includes(id);
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => toggleService(id)}
                      title={isSelected ? "Click to stop limiting to this service" : "Limit search to this service"}
                      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium transition cursor-pointer border ${
                        isSelected
                          ? "border-neutral-900 bg-neutral-900 text-white dark:border-neutral-100 dark:bg-neutral-100 dark:text-neutral-900"
                          : "border-neutral-200 dark:border-neutral-800 bg-neutral-50 dark:bg-neutral-800/50 text-neutral-600 dark:text-neutral-400 hover:border-neutral-300 dark:hover:border-neutral-700"
                      }`}
                    >
                      <span className="w-2 h-2 rounded-full" style={{ backgroundColor: srv.color }} />
                      <span>{srv.name}</span>
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          <Divider variant="subtle" />
          <FormatPicker profiles={profiles} activeProfileId={activeProfileId} onSelect={onSelectProfile} id="search-format-picker" />
        </form>
      </Card>

      {/* Queue status + links sent from the search bar */}
      <Card padding={4} elevation="low" id="search-queue-status">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div className="flex items-center gap-4 text-xs flex-wrap">
            <span className="inline-flex items-center gap-1.5">
              <Download className="w-4 h-4 text-brand-500" />
              <Text type="label" weight="medium" color="primary">Download queue</Text>
            </span>
            <span className="text-brand-600 dark:text-brand-400">{queueStats.active} downloading</span>
            <span className="text-neutral-500">{queueStats.waiting} waiting</span>
            {downloadsPaused && <span className="text-amber-600 dark:text-amber-400 font-medium">paused</span>}
            <span className="text-neutral-500">{queueStats.completed} done</span>
            {queueStats.failed > 0 && <span className="text-red-500">{queueStats.failed} failed</span>}
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            <Button
              variant={downloadsPaused ? "primary" : "secondary"}
              size="sm"
              label={downloadsPaused ? "Resume" : "Pause"}
              icon={downloadsPaused ? <Play className="w-3.5 h-3.5" /> : <Pause className="w-3.5 h-3.5" />}
              onClick={() => onPauseToggle()}
              id="btn-dashboard-pause"
            />
            {queueStats.active > 0 && (
              <Button
                variant="secondary"
                size="sm"
                label="Stop"
                icon={<StopCircle className="w-3.5 h-3.5" />}
                onClick={() => onStop()}
                id="btn-dashboard-stop"
              />
            )}
            <Button
              variant="secondary"
              size="sm"
              label="Open folder"
              icon={<FolderOpen className="w-3.5 h-3.5" />}
              onClick={() => onOpenFolder()}
              id="btn-dashboard-open-folder"
            />
            <Button
              variant="secondary"
              size="sm"
              label={totalInQueue > 0 ? `Open queue (${totalInQueue})` : "Open queue"}
              onClick={onOpenQueue}
              id="btn-open-queue"
            />
          </div>
        </div>
        {downloadsPaused && (
          <p className="mt-2 text-xs text-amber-600 dark:text-amber-400">
            Downloads are paused – new tracks are queued but only start after Resume.
          </p>
        )}

        {linkActivity.length > 0 && (
          <div className="mt-3 pt-3 border-t border-neutral-100 dark:border-neutral-800/80 space-y-1.5">
            {linkActivity.map((a) => (
              <div key={a.id} className="flex items-center gap-2 text-xs min-w-0">
                {a.status === "sending" && <Loader2 className="w-3.5 h-3.5 animate-spin text-neutral-400 shrink-0" />}
                {a.status === "queued" && <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0" />}
                {a.status === "failed" && <XCircle className="w-3.5 h-3.5 text-red-500 shrink-0" />}
                <span className="font-mono text-[11px] text-neutral-500 truncate" title={a.url}>
                  {a.url}
                </span>
                <span
                  className={`shrink-0 ${
                    a.status === "failed" ? "text-red-500" : a.status === "queued" ? "text-emerald-600 dark:text-emerald-400" : "text-neutral-400"
                  }`}
                >
                  {a.status === "sending" && "adding …"}
                  {a.status === "queued" && "added – download starts automatically"}
                  {a.status === "failed" && (a.message || "failed")}
                </span>
              </div>
            ))}
          </div>
        )}
      </Card>

      <SectionHeader
        title={lastQuery ? `Results for “${lastQuery}”` : "Search results"}
        count={`${results.length} items`}
        badgeVariant="neutral"
        description="Download adds the item to the download queue. Albums and playlists are split into their tracks, which appear in the queue right away and download one after another."
      />

      {results.length < 1 ? (
        <Card padding={6} elevation="low" id="search-empty-card">
          <EmptyState
            title={isSearching ? "Searching …" : lastQuery ? "Nothing found" : "Start a search"}
            description={
              isSearching
                ? "Searching all connected services – this can take a few seconds."
                : lastQuery
                ? "Try a different spelling, another type filter or another service."
                : "Type a song, artist, album or playlist name and press Enter. Pasting a Spotify, Deezer, Tidal, Qobuz, Apple Music, SoundCloud or YouTube link downloads it immediately."
            }
          />
        </Card>
      ) : (
        <Card padding={0} elevation="low" id="results-list">
          {/* Sort selector (all screen sizes; mirrors the clickable headers) */}
          <div className="flex items-center justify-end gap-2 px-4 pt-3 pb-1 text-xs text-neutral-500">
            <label htmlFor="results-sort">Sort:</label>
            <select
              id="results-sort"
              value={`${sortKey}:${sortDir}`}
              onChange={(e) => {
                const [key, dir] = e.target.value.split(":") as [SortKey, SortDir];
                setSortKey(key);
                setSortDir(dir);
              }}
              className="rounded-md border border-neutral-200 dark:border-neutral-700 bg-white dark:bg-neutral-900 text-neutral-800 dark:text-neutral-200 px-2 py-1 text-xs cursor-pointer"
            >
              {SORT_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
          {/* Column headers (desktop) */}
          <div className={`hidden md:grid md:grid-cols-[minmax(0,1fr)_56px_104px_64px_88px_150px] gap-x-4 px-4 py-2.5 border-b border-neutral-200 dark:border-neutral-800 text-[11px] font-medium uppercase tracking-wide text-neutral-500`}>
            <span className="flex items-center gap-3">
              {sortHeader("name", "Result")}
              <span className="normal-case tracking-normal font-normal text-neutral-400">·</span>
              {sortHeader("artist", "Artist")}
            </span>
            <span>Cover</span>
            <span>{sortHeader("type", "Type")}</span>
            <span className="flex justify-center">{sortHeader("service", "Service", "center")}</span>
            <span className="flex justify-end">{sortHeader("duration", "Duration", "right")}</span>
            <span />
          </div>
          <ul role="list">
            {sortedResults.map((item) => {
              const serviceInfo = getServiceInfo(item.item_service);
              const pretty = prettifyResult(item);
              const state = itemState[item.id];
              const typeLabel = TYPE_LABELS[item.item_type] ?? item.item_type;
              const details = [
                item.item_type !== "artist" ? item.artist : "",
                item.album && item.album !== pretty.name ? item.album : "",
                pretty.year,
                pretty.genres,
              ].filter(Boolean).join(" · ");
              const duration = formatDuration(item.duration_seconds);
              const trackCount = item.item_count ?? (pretty.tracks ? Number(pretty.tracks) : undefined);
              const isCollection = item.item_type === "album" || item.item_type === "playlist";
              const iconFile = SERVICE_ICON[normalizeServiceId(item.item_service)];

              return (
                <li
                  key={item.id}
                  id={`media-row-${item.id}`}
                  className={`grid grid-cols-[48px_minmax(0,1fr)_auto] md:grid-cols-[minmax(0,1fr)_56px_104px_64px_88px_150px] gap-x-3 md:gap-x-4 items-center px-4 py-2.5 border-b last:border-b-0 border-neutral-100 dark:border-neutral-800/80 hover:bg-neutral-50 dark:hover:bg-neutral-800/40 transition`}
                >
                  {/* Result name as returned by the service */}
                  <div className="min-w-0 col-start-2 md:col-start-auto row-start-1 md:row-start-auto">
                    <div className="flex items-center gap-1.5 min-w-0">
                      <Text as="span" type="body" weight="semibold" color="primary" maxLines={1}>
                        {pretty.name}
                      </Text>
                      {pretty.explicit && (
                        <span className="text-[9px] font-bold text-neutral-500 border border-neutral-300 dark:border-neutral-700 px-1 rounded shrink-0" title="Explicit">
                          E
                        </span>
                      )}
                    </div>
                    {details && (
                      <Text as="p" type="supporting" color="secondary" maxLines={1}>
                        {details}
                      </Text>
                    )}
                    {item.unavailable_reason && (
                      <p className="flex items-center gap-1 text-[11px] text-amber-600 dark:text-amber-400">
                        <AlertTriangle className="w-3 h-3 shrink-0" />
                        {item.unavailable_reason}
                      </p>
                    )}
                    {previewErrors[item.id] && (
                      <p className="text-[11px] text-amber-600 dark:text-amber-400">{previewErrors[item.id]}</p>
                    )}
                    {/* compact meta line on small screens */}
                    <p className="md:hidden text-[11px] text-neutral-500 mt-0.5">
                      {typeLabel} · {serviceInfo.name}
                      {duration ? ` · ${duration}` : trackCount ? ` · ${trackCount} tracks` : ""}
                    </p>
                  </div>

                  {/* Cover – doubles as preview play button for tracks */}
                  <div
                    className={`group relative w-12 h-12 overflow-hidden bg-neutral-100 dark:bg-neutral-800 border border-neutral-200/60 dark:border-neutral-700/60 flex items-center justify-center col-start-1 md:col-start-auto row-start-1 md:row-start-auto ${
                      item.item_type === "artist" ? "rounded-full" : "rounded-md"
                    }`}
                  >
                    {item.thumbnail ? (
                      <img src={item.thumbnail} alt="" className="w-full h-full object-cover" loading="lazy" />
                    ) : (
                      <Music2 className="w-5 h-5 text-neutral-400" />
                    )}
                    {PREVIEWABLE.has(item.item_type) && !item.unavailable_reason && (
                      <button
                        type="button"
                        onClick={() => togglePreview(item, pretty.name)}
                        aria-label={previewId === item.id && previewState === "playing" ? `Pause preview of ${pretty.name}` : `Play preview of ${pretty.name}`}
                        title={previewErrors[item.id] || "Play a 30-second preview"}
                        id={`btn-preview-${item.id}`}
                        className={`absolute inset-0 flex items-center justify-center bg-black/45 text-white transition cursor-pointer focus-visible:opacity-100 ${
                          previewId === item.id ? "opacity-100" : "opacity-0 group-hover:opacity-100"
                        }`}
                      >
                        {previewId === item.id && previewState === "loading" ? (
                          <Loader2 className="w-5 h-5 animate-spin" />
                        ) : previewId === item.id && previewState === "playing" ? (
                          <Pause className="w-5 h-5" fill="currentColor" />
                        ) : (
                          <Play className="w-5 h-5" fill="currentColor" />
                        )}
                      </button>
                    )}
                    {previewId === item.id && (
                      <span
                        className="absolute left-0 bottom-0 h-1 bg-brand-400"
                        style={{ width: `${Math.round(previewProgress * 100)}%` }}
                      />
                    )}
                  </div>

                  {/* Type */}
                  <div className="hidden md:block">
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-neutral-100 dark:bg-neutral-800 text-neutral-600 dark:text-neutral-300">
                      {TYPE_ICONS[item.item_type]}
                      {typeLabel}
                    </span>
                  </div>

                  {/* Service symbol */}
                  <div className="hidden md:flex justify-center" title={serviceInfo.name}>
                    {iconFile ? (
                      <img src={`service-icons/${iconFile}`} alt={serviceInfo.name} className="w-6 h-6 rounded-md object-contain" />
                    ) : (
                      <span className="w-3 h-3 rounded-full" style={{ backgroundColor: serviceInfo.color }} />
                    )}
                  </div>

                  {/* Duration (min:sec) */}
                  <div className="hidden md:block text-right font-mono text-xs tabular-nums text-neutral-600 dark:text-neutral-300">
                    {duration ? (
                      duration
                    ) : isCollection && trackCount ? (
                      <span className="font-sans text-[11px] text-neutral-500">{trackCount} tracks</span>
                    ) : (
                      <span className="text-neutral-400">–</span>
                    )}
                  </div>

                  {/* Action */}
                  <div className="flex justify-end col-start-3 md:col-start-auto row-start-1 md:row-start-auto">
                    <Button
                      variant={state === "queued" ? "secondary" : "primary"}
                      size="sm"
                      label={
                        item.unavailable_reason
                          ? "Not available"
                          : state === "queued"
                          ? "In queue"
                          : state === "failed"
                          ? "Retry"
                          : item.item_type === "artist"
                          ? "Download all"
                          : "Download"
                      }
                      icon={
                        state === "queued" ? (
                          <CheckCircle2 className="w-3.5 h-3.5 text-green-600" />
                        ) : state === "failed" ? (
                          <XCircle className="w-3.5 h-3.5" />
                        ) : (
                          <Download className="w-3.5 h-3.5" />
                        )
                      }
                      isLoading={state === "sending"}
                      isDisabled={Boolean(item.unavailable_reason) || state === "queued" || state === "sending"}
                      onClick={() => handleQueueItem(item)}
                      id={`btn-queue-${item.id}`}
                    />
                  </div>
                </li>
              );
            })}
          </ul>
        </Card>
      )}
    </div>
  );
};
