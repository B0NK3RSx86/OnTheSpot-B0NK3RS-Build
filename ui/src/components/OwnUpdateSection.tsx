// Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
import { AlertTriangle, CheckCircle2, Download, ExternalLink, Loader2, RefreshCw, Rocket, X } from "lucide-react";
import React, { useCallback, useEffect, useState } from "react";
import {
  cancelOwnUpdate,
  checkOwnUpdate,
  fetchOwnUpdateStatus,
  installOwnUpdate,
  openExternal,
  OwnUpdateCheck,
  OwnUpdateDownload,
} from "../lib/api";

interface OwnUpdateSectionProps {
  /** True while "Update from file" is preparing/restarting – nothing to start then. */
  busy: boolean;
  /** The download is done and the tested install process has taken over. */
  onInstalling: (fromVersion: string, toVersion: string) => void;
}

const buttonBase =
  "flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed";
const buttonPrimary = `${buttonBase} bg-brand-600 hover:bg-brand-700 text-white shadow-xs`;
const buttonSecondary = `${buttonBase} border border-neutral-300 dark:border-neutral-700 bg-white dark:bg-neutral-800 text-neutral-800 dark:text-neutral-200 hover:bg-neutral-50 dark:hover:bg-neutral-700`;

const mb = (bytes = 0) => `${(bytes / (1024 * 1024)).toFixed(1)} MB`;

export const OwnUpdateSection: React.FC<OwnUpdateSectionProps> = ({ busy, onInstalling }) => {
  const [info, setInfo] = useState<OwnUpdateCheck | null>(null);
  const [download, setDownload] = useState<OwnUpdateDownload>({ phase: "idle" });
  const [activeDownloads, setActiveDownloads] = useState(0);
  const [checking, setChecking] = useState(false);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const status = await fetchOwnUpdateStatus();
      setInfo(status.check);
      setDownload(status.download);
      setActiveDownloads(status.active_downloads);
    } catch {
      /* server not reachable right now */
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  // Follow the download; once it is verified the install process takes over.
  const running = ["downloading", "verifying"].includes(download.phase);
  useEffect(() => {
    if (!running) return;
    const timer = window.setInterval(async () => {
      try {
        const status = await fetchOwnUpdateStatus();
        setDownload(status.download);
        if (status.download.phase === "installing") {
          window.clearInterval(timer);
          onInstalling(status.download.from_version || "", status.download.to_version || "");
        }
      } catch {
        /* keep trying */
      }
    }, 700);
    return () => window.clearInterval(timer);
  }, [running, onInstalling]);

  const checkNow = async () => {
    setChecking(true);
    setError("");
    try {
      setInfo(await checkOwnUpdate());
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setChecking(false);
    }
  };

  const install = async (mode: "now" | "after") => {
    setStarting(true);
    setError("");
    try {
      setDownload(await installOwnUpdate(mode));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setStarting(false);
    }
  };

  const percent = download.total ? Math.min(100, Math.round(((download.received || 0) / download.total) * 100)) : 0;
  const checkedAt = info?.checked_at ? new Date(info.checked_at * 1000).toLocaleTimeString() : "";
  const failed = download.phase === "error" || download.phase === "cancelled";
  const canInstall = !!info?.update_available && !!info?.file && !!info?.supported && !busy && !running;

  return (
    <div className="mt-4 border-t border-neutral-200 dark:border-neutral-800 pt-4" id="own-update">
      <div className="flex items-center justify-between gap-3">
        <p className="flex items-center gap-1.5 text-xs font-bold text-neutral-800 dark:text-neutral-200">
          <Rocket className="h-4 w-4 text-brand-600 dark:text-brand-400" />
          OnTheSpot-B0NK3RS-Build updates
        </p>
        <button type="button" id="btn-own-update-check" onClick={() => void checkNow()} disabled={checking || running || busy} className={buttonSecondary}>
          <RefreshCw className={`h-3.5 w-3.5 ${checking ? "animate-spin" : ""}`} />
          {checking ? "Checking…" : "Check for updates"}
        </button>
      </div>

      <div className="mt-2 text-xs" id="own-update-status">
        {!info ? (
          <p className="flex items-center gap-2 text-neutral-500 dark:text-neutral-400">
            <Loader2 className="h-4 w-4 animate-spin text-brand-500" /> Reading the update status…
          </p>
        ) : info.error && !info.update_available ? (
          <p className="text-neutral-500 dark:text-neutral-400">{info.error}</p>
        ) : info.update_available ? (
          <div className="rounded-lg border border-brand-500/40 bg-brand-500/10 p-3">
            <p className="text-sm font-bold text-brand-800 dark:text-brand-300">
              New version available: v{info.latest_version}
              <span className="ml-1 font-normal text-neutral-600 dark:text-neutral-400">(running v{info.current_version})</span>
            </p>
            {info.published && <p className="mt-0.5 text-[11px] text-neutral-500 dark:text-neutral-400">Published {info.published}</p>}
            {info.notes && <p className="mt-1 whitespace-pre-line text-[11px] text-neutral-700 dark:text-neutral-300">{info.notes}</p>}
            {info.file && (
              <p className="mt-1 text-[11px] text-neutral-500 dark:text-neutral-400">
                Download for this system: <span className="font-mono">{info.file.name}</span> ({mb(info.file.size)})
              </p>
            )}
            {info.error && <p className="mt-1 text-[11px] text-amber-700 dark:text-amber-400">{info.error}</p>}
            <div className="mt-2 flex flex-wrap gap-2">
              {canInstall &&
                (activeDownloads > 0 ? (
                  <>
                    <button type="button" id="btn-own-update-install" className={buttonPrimary} disabled={starting} onClick={() => void install("after")}>
                      <Download className="h-3.5 w-3.5" /> Download & install after the running downloads
                    </button>
                    <button type="button" className={buttonSecondary} disabled={starting} onClick={() => void install("now")}>
                      Download & install now
                    </button>
                  </>
                ) : (
                  <button type="button" id="btn-own-update-install" className={buttonPrimary} disabled={starting} onClick={() => void install("now")}>
                    {starting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
                    Download & install
                  </button>
                ))}
              <button type="button" className={buttonSecondary} onClick={() => void openExternal(info.release_url)}>
                <ExternalLink className="h-3.5 w-3.5" /> Release page
              </button>
            </div>
          </div>
        ) : (
          <p className="flex items-center gap-2 text-neutral-600 dark:text-neutral-300">
            <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
            You are running the newest version (v{info.current_version}).
          </p>
        )}
      </div>

      {running && (
        <div className="mt-3 rounded-lg border border-neutral-200 dark:border-neutral-800 p-3" id="own-update-progress">
          <div className="flex items-center justify-between gap-2 text-xs">
            <p className="flex items-center gap-1.5 font-semibold text-neutral-800 dark:text-neutral-200">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-brand-500" />
              {download.phase === "verifying" ? "Checking the download…" : `Downloading v${download.to_version}…`}
            </p>
            {download.phase === "downloading" && (
              <button type="button" id="btn-own-update-cancel" className={buttonSecondary} onClick={() => void cancelOwnUpdate()}>
                <X className="h-3.5 w-3.5" /> Cancel
              </button>
            )}
          </div>
          <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-neutral-200 dark:bg-neutral-800">
            <div className="h-full rounded-full bg-brand-gradient transition-all" style={{ width: `${download.phase === "verifying" ? 100 : percent}%` }} />
          </div>
          <p className="mt-1 text-[11px] text-neutral-500 dark:text-neutral-400">
            {mb(download.received)} of {mb(download.total)} · {percent}%
            {download.speed ? ` · ${mb(download.speed)}/s` : ""}
          </p>
          <ol className="mt-2 space-y-0.5 text-[11px] text-neutral-600 dark:text-neutral-400">
            <li>1. Download {download.phase !== "downloading" ? "✓" : "…"}</li>
            <li>2. Check size and checksum {download.phase === "verifying" ? "…" : ""}</li>
            <li>3. Prepare, swap the program files and restart (as with “Update from file”)</li>
          </ol>
        </div>
      )}

      {failed && download.error && (
        <div className="mt-3 rounded-lg border-2 border-red-500/60 bg-red-500/10 p-3 text-xs" id="own-update-error">
          <p className="flex items-center gap-1.5 font-bold text-red-700 dark:text-red-400">
            <AlertTriangle className="h-4 w-4 shrink-0" /> {download.error}
          </p>
          <p className="mt-1 text-neutral-600 dark:text-neutral-400">OnTheSpot was not changed. You can try again.</p>
        </div>
      )}
      {error && (
        <div className="mt-3 rounded-lg border-2 border-red-500/60 bg-red-500/10 p-3 text-xs">
          <p className="flex items-center gap-1.5 font-bold text-red-700 dark:text-red-400">
            <AlertTriangle className="h-4 w-4 shrink-0" /> {error}
          </p>
        </div>
      )}

      {checkedAt && (
        <p className="mt-2 text-[10px] text-neutral-400 dark:text-neutral-500">
          Last checked {checkedAt} · Repository: {info?.repository}
        </p>
      )}
    </div>
  );
};
