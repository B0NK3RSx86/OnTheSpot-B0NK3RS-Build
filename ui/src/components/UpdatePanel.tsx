// Modified for OnTheSpot-B0NK3RS-Build by B0NK3RS (2026). Changes: see docs/CHANGELOG.md
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  FileArchive,
  FileText,
  History,
  Info,
  Loader2,
  RefreshCw,
  Sparkles,
  Upload,
  X,
} from "lucide-react";
import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  applyLocalUpdate,
  discardLocalUpdate,
  fetchLocalUpdateLog,
  fetchLocalUpdateStatus,
  fetchUpdateInfo,
  LocalUpdateFile,
  LocalUpdateStatus,
  uploadLocalUpdate,
} from "../lib/api";
import { openExternal } from "../lib/api";
import { UpdateInfo } from "../types";
import { OwnUpdateSection } from "./OwnUpdateSection";
import { TranslocationNotice } from "./TranslocationNotice";

interface UpdatePanelProps {
  currentVersion: string;
}

const formatSize = (bytes: number) => {
  if (!bytes) return "";
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
};

type Phase = "idle" | "uploading" | "review" | "preparing" | "starting" | "waiting" | "restarting" | "done" | "stuck";

const STUCK_AFTER_MS = 3 * 60 * 1000; // offline that long: assume the restart failed
const SLOW_AFTER_MS = 2 * 60 * 1000; // no progress that long while preparing

const COMPARISON_TEXT: Record<string, string> = {
  newer: "newer than the running version",
  same: "the same version that is running",
  older: "older than the running version",
  unknown: "a version that could not be read from the file",
};

const buttonBase =
  "flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed";
const buttonPrimary = `${buttonBase} bg-brand-600 hover:bg-brand-700 text-white shadow-xs`;
const buttonSecondary = `${buttonBase} border border-neutral-300 dark:border-neutral-700 bg-white dark:bg-neutral-800 text-neutral-800 dark:text-neutral-200 hover:bg-neutral-50 dark:hover:bg-neutral-700`;

export const UpdatePanel: React.FC<UpdatePanelProps> = ({ currentVersion }) => {
  const [status, setStatus] = useState<UpdateInfo | null>(null);
  const [checking, setChecking] = useState(true);

  const [local, setLocal] = useState<LocalUpdateStatus | null>(null);
  const [file, setFile] = useState<LocalUpdateFile | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [target, setTarget] = useState<{ from: string; to: string; restore: boolean } | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [progress, setProgress] = useState<LocalUpdateStatus["progress"] | null>(null);
  const [slow, setSlow] = useState(false);
  const [logText, setLogText] = useState<string | null>(null);
  const [logPath, setLogPath] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  const toggleLog = async () => {
    if (logText !== null) {
      setLogText(null);
      return;
    }
    try {
      const result = await fetchLocalUpdateLog();
      setLogText(result.text || "(The update log is empty – no update has been started on this computer yet.)");
      setLogPath(result.path);
    } catch {
      setLogText("(The update log could not be read.)");
    }
  };

  const check = useCallback(async (force = false) => {
    setChecking(true);
    try {
      const result = await fetchUpdateInfo(force);
      if (result) setStatus(result);
    } catch {
      /* the online check is only a hint */
    } finally {
      setChecking(false);
    }
  }, []);

  const loadLocal = useCallback(async () => {
    try {
      const result = await fetchLocalUpdateStatus();
      setLocal(result);
      if (result.pending) {
        setFile(result.pending);
        setPhase((current) => (current === "idle" ? "review" : current));
      }
    } catch {
      /* server not reachable right now */
    }
  }, []);

  useEffect(() => {
    void check();
    void loadLocal();
  }, [check, loadLocal]);

  // While updating: follow the preparation, wait until the old version is
  // gone and the new one answers, then reload the page into the new version.
  useEffect(() => {
    if (!target) return;
    let offlineSince = 0;
    let sawOffline = false;
    let finished = false;
    let lastProgressKey = "";
    let lastProgressAt = Date.now();
    const stop = () => {
      finished = true;
      window.clearInterval(timer);
    };
    const timer = window.setInterval(async () => {
      if (finished) return;
      try {
        const result = await fetchLocalUpdateStatus();
        if (sawOffline) {
          stop();
          setPhase("done");
          window.setTimeout(() => window.location.reload(), 1200);
          return;
        }
        setLocal(result);
        const p = result.progress;
        if (result.update_error && !result.shutting_down && !p?.active) {
          // Preparing failed or the helper could not start; OnTheSpot stayed open.
          stop();
          setError(result.update_error);
          setTarget(null);
          setPhase("idle");
          setProgress(null);
          return;
        }
        const key = `${p?.step}:${p?.done}`;
        if (key !== lastProgressKey) {
          lastProgressKey = key;
          lastProgressAt = Date.now();
          setSlow(false);
        } else if (Date.now() - lastProgressAt > SLOW_AFTER_MS) {
          setSlow(true);
        }
        setProgress(p || null);
        if (p?.active && (p.step === "checking" || p.step === "unpacking")) setPhase("preparing");
        else if (result.shutting_down && result.active_downloads > 0) setPhase("waiting");
        else setPhase("starting");
      } catch {
        if (!sawOffline) offlineSince = Date.now();
        sawOffline = true;
        setPhase("restarting");
        if (Date.now() - offlineSince > STUCK_AFTER_MS) {
          stop();
          setPhase("stuck");
        }
      }
    }, 1500);
    return () => window.clearInterval(timer);
  }, [target]);

  const chooseFile = async (selected: File | undefined) => {
    if (!selected) return;
    setError("");
    setConfirmed(false);
    setPhase("uploading");
    try {
      const result = await uploadLocalUpdate(selected);
      setFile(result);
      setPhase("review");
    } catch (err) {
      setFile(null);
      setPhase("idle");
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  const cancel = async () => {
    await discardLocalUpdate().catch(() => undefined);
    setFile(null);
    setPhase("idle");
    setError("");
  };

  const start = async (source: "upload" | "backup", mode: "now" | "after") => {
    setError("");
    setSubmitting(true); // instant feedback – unpacking can take a while
    try {
      const result = await applyLocalUpdate(source, mode, source === "backup" || confirmed);
      setProgress({ active: true, step: "checking", done: 0, total: 0, started: Date.now() / 1000 });
      setTarget({ from: result.from_version, to: result.to_version, restore: source === "backup" });
      setPhase("preparing");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSubmitting(false);
    }
  };

  const activeDownloads = local?.active_downloads ?? 0;
  const runtime = local?.runtime;
  const backup = local?.backup;
  const busy = ["preparing", "starting", "waiting", "restarting", "done", "stuck"].includes(phase);
  const percent = progress?.total ? Math.min(100, Math.round((progress.done / progress.total) * 100)) : 0;
  const checkedAt = status?.checked_at ? new Date(status.checked_at * 1000).toLocaleTimeString() : "";
  const releaseUrl = status?.release_url || "";

  const installButtons = (source: "upload" | "backup", disabled: boolean, label: string) =>
    submitting ? (
      <button type="button" className={buttonPrimary} disabled id="btn-update-preparing">
        <Loader2 className="h-3.5 w-3.5 animate-spin" />
        Preparing update…
      </button>
    ) : activeDownloads > 0 ? (
      <>
        <button type="button" className={buttonPrimary} disabled={disabled} onClick={() => void start(source, "after")}>
          {label} after the running downloads
        </button>
        <button type="button" className={buttonSecondary} disabled={disabled} onClick={() => void start(source, "now")}>
          {label} now
        </button>
      </>
    ) : (
      <button type="button" className={buttonPrimary} disabled={disabled} onClick={() => void start(source, "now")}>
        {label}
      </button>
    );

  return (
    <section className="mt-6 rounded-xl border border-neutral-200 dark:border-neutral-800 bg-white dark:bg-neutral-900/60 p-5 shadow-xs">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
        <div>
          <p className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-brand-600 dark:text-brand-400">
            <Sparkles className="h-3.5 w-3.5" /> Application Release & Updates
          </p>
          <h3 className="mt-1.5 text-base font-bold text-neutral-900 dark:text-neutral-100">Keep OnTheSpot Current</h3>
          <p className="mt-1 text-xs text-neutral-500 dark:text-neutral-400">
            Running version{" "}
            <span className="font-mono font-medium text-neutral-700 dark:text-neutral-300">
              v{local?.current_version || String(currentVersion || "").replace(/^v/, "")}
            </span>
            {runtime?.supported ? ` · ${runtime.label}` : ""}
          </p>
          {runtime?.supported && runtime.location && (
            <p className="mt-0.5 text-[11px] text-neutral-400 dark:text-neutral-500 break-all" id="update-runtime-location">
              Runs from <span className="font-mono">{runtime.location}</span>
              {runtime.translocated && (
                <span className="ml-1 font-semibold text-amber-600 dark:text-amber-400">(read-only copy)</span>
              )}
            </p>
          )}
        </div>
      </div>

      {/* Online update from the build's own GitHub releases */}
      <OwnUpdateSection
        busy={busy || phase === "uploading" || submitting}
        onInstalling={(from, to) => {
          setError("");
          setProgress({ active: true, step: "checking", done: 0, total: 0, started: Date.now() / 1000 });
          setTarget({ from, to, restore: false });
          setPhase("preparing");
        }}
      />

      {/* Update from a local file */}
      <div className="mt-4 border-t border-neutral-200 dark:border-neutral-800 pt-4">
        <p className="flex items-center gap-1.5 text-xs font-bold text-neutral-800 dark:text-neutral-200">
          <FileArchive className="h-4 w-4 text-brand-600 dark:text-brand-400" />
          Update from file
        </p>

        {runtime && !runtime.supported ? (
          <p className="mt-1.5 text-xs text-neutral-500 dark:text-neutral-400">{runtime.reason}</p>
        ) : runtime?.translocated ? (
          <div className="mt-3">
            <TranslocationNotice
              id="update-translocation"
              command={runtime.fix_command || "xattr -cr /Applications/OnTheSpot.app"}
              originalPath={runtime.original_path}
            />
          </div>
        ) : (
          <>
            <p className="mt-1 text-[11px] text-neutral-500 dark:text-neutral-400">
              Choose the zip of a new version{runtime?.zip_hint ? ` (${runtime.zip_hint})` : ""}. OnTheSpot closes, swaps the
              program files and starts the new version. Settings, accounts, queue and history stay as they are; the current
              version is kept as backup.
            </p>

            <input
              ref={inputRef}
              type="file"
              accept=".zip,application/zip"
              className="hidden"
              id="update-file-input"
              onChange={(event) => void chooseFile(event.target.files?.[0])}
            />

            {phase === "idle" || phase === "uploading" ? (
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  id="btn-update-from-file"
                  className={buttonPrimary}
                  disabled={phase === "uploading"}
                  onClick={() => inputRef.current?.click()}
                >
                  {phase === "uploading" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
                  {phase === "uploading" ? "Checking file…" : "Update from file…"}
                </button>
                {backup && (
                  <button
                    type="button"
                    id="btn-restore-previous"
                    className={buttonSecondary}
                    disabled={phase === "uploading"}
                    onClick={() => {
                      setTarget(null);
                      setFile(null);
                      setPhase("review");
                    }}
                  >
                    <History className="h-3.5 w-3.5" />
                    Restore previous version (v{backup.version})
                  </button>
                )}
              </div>
            ) : null}

            {/* Review: an uploaded file, or the restore of the backup */}
            {phase === "review" && file && (
              <div
                className={`mt-3 rounded-lg border p-3 ${
                  file.compatible
                    ? "border-emerald-500/30 bg-emerald-500/10"
                    : "border-red-500/30 bg-red-500/10"
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-bold text-neutral-900 dark:text-neutral-100">
                      v{file.current_version || "?"} → v{file.version || "?"}
                    </p>
                    <p className="mt-0.5 text-[11px] text-neutral-600 dark:text-neutral-400 break-all">
                      {file.file_name} · {file.kind_label} · {formatSize(file.size)}
                    </p>
                    <p className="mt-0.5 text-[10px] font-mono text-neutral-500 dark:text-neutral-500 break-all">
                      SHA-256: {file.sha256}
                    </p>
                  </div>
                  <button type="button" onClick={() => void cancel()} className="text-neutral-400 hover:text-neutral-700 dark:hover:text-neutral-200" aria-label="Discard file">
                    <X className="h-4 w-4" />
                  </button>
                </div>

                {!file.compatible ? (
                  <p className="mt-2 flex items-start gap-1.5 text-xs text-red-700 dark:text-red-400">
                    <AlertTriangle className="h-4 w-4 shrink-0" />
                    {file.problem}
                  </p>
                ) : (
                  <>
                    {file.needs_confirmation && (
                      <label className="mt-2 flex items-start gap-2 text-xs text-amber-700 dark:text-amber-400 cursor-pointer">
                        <input
                          type="checkbox"
                          className="mt-0.5"
                          checked={confirmed}
                          onChange={(event) => setConfirmed(event.target.checked)}
                        />
                        <span>
                          This is {COMPARISON_TEXT[file.comparison] || COMPARISON_TEXT.unknown}. Install it anyway.
                        </span>
                      </label>
                    )}
                    <p className="mt-2 text-[11px] text-neutral-500 dark:text-neutral-400">
                      {activeDownloads > 0
                        ? `${activeDownloads} download(s) running. “After the running downloads” waits until they are finished and then updates; “Now” interrupts them – they continue after the restart.`
                        : "Compare the SHA-256 with the changelog if you like."}
                    </p>
                    <div className="mt-2.5 flex flex-wrap items-center gap-2">
                      {installButtons("upload", file.needs_confirmation && !confirmed, "Install & restart")}
                      {!submitting && (
                        <button type="button" className={buttonSecondary} onClick={() => void cancel()}>
                          Cancel
                        </button>
                      )}
                    </div>
                    {file.needs_confirmation && !confirmed && !submitting && (
                      <p className="mt-1.5 text-[11px] font-medium text-amber-700 dark:text-amber-400" id="update-confirm-hint">
                        The button is locked because this version is not newer – tick the box above to install it anyway.
                      </p>
                    )}
                  </>
                )}
              </div>
            )}

            {phase === "review" && !file && backup && (
              <div className="mt-3 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3">
                <p className="text-sm font-bold text-neutral-900 dark:text-neutral-100">
                  v{local?.current_version} → v{backup.version}
                </p>
                <p className="mt-0.5 text-[11px] text-neutral-600 dark:text-neutral-400">
                  Restores the version that ran before the last update. v{local?.current_version} becomes the backup, so you can
                  switch back again.
                </p>
                <div className="mt-2.5 flex flex-wrap items-center gap-2">
                  {installButtons("backup", false, "Restore & restart")}
                  <button type="button" className={buttonSecondary} onClick={() => setPhase("idle")}>
                    Cancel
                  </button>
                </div>
              </div>
            )}

            {busy && target && (
              <div
                className="mt-3 rounded-lg border border-brand-500/30 bg-brand-500/10 p-3 text-xs text-neutral-700 dark:text-neutral-300"
                id="update-progress"
              >
                <p className="flex items-center gap-2 font-bold">
                  {phase === "done" ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  ) : phase === "stuck" ? (
                    <AlertTriangle className="h-4 w-4 text-amber-600" />
                  ) : (
                    <Loader2 className="h-4 w-4 animate-spin text-brand-600" />
                  )}
                  {target.restore ? "Restoring" : "Updating"} v{target.from} → v{target.to}
                </p>
                <ol className="mt-2 space-y-0.5">
                  {[
                    { id: "preparing", text: progress?.step === "unpacking" && progress.total
                      ? `Unpacking the update – ${progress.done.toLocaleString()} / ${progress.total.toLocaleString()} files`
                      : "Checking and unpacking the update" },
                    { id: "starting", text: phase === "waiting"
                      ? `Waiting for the running downloads to finish (${activeDownloads} running) – the update continues by itself`
                      : "Saving the queue and closing OnTheSpot" },
                    { id: "restarting", text: runtime?.kind?.startsWith("windows")
                      ? "Swapping the program files and starting the new version – the “OnTheSpot update” window shows each step"
                      : "Swapping the program files and starting the new version" },
                    { id: "done", text: "Done – loading the new version" },
                  ].map((step, index) => {
                    const order = ["preparing", "starting", "restarting", "done"];
                    const current = order.indexOf(phase === "waiting" ? "starting" : phase === "stuck" ? "restarting" : phase);
                    const state = index < current ? "done" : index === current ? "now" : "later";
                    return (
                      <li
                        key={step.id}
                        className={`flex items-center gap-1.5 ${
                          state === "later" ? "text-neutral-400 dark:text-neutral-500" : state === "now" ? "font-semibold" : ""
                        }`}
                      >
                        <span className="w-4 text-center">{state === "done" ? "✓" : state === "now" ? "›" : "·"}</span>
                        {step.text}
                      </li>
                    );
                  })}
                </ol>
                {phase === "preparing" && progress?.total ? (
                  <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-brand-500/20">
                    <div className="h-full bg-brand-gradient transition-all" style={{ width: `${percent}%` }} />
                  </div>
                ) : null}
                {slow && phase === "preparing" && (
                  <p className="mt-2 text-amber-700 dark:text-amber-400">
                    This takes longer than usual – Windows Defender checks every new file. Please keep this page open.
                  </p>
                )}
                {phase === "stuck" && (
                  <div className="mt-2 text-amber-800 dark:text-amber-300 space-y-1">
                    <p className="font-semibold">OnTheSpot did not come back within 3 minutes.</p>
                    <p>
                      Start OnTheSpot by hand. If the old version starts, the update was put back; the reason is in the update
                      log. To update by hand: close OnTheSpot, unpack the zip and replace the program files.
                    </p>
                  </div>
                )}
              </div>
            )}
          </>
        )}

        {error && (
          <div className="mt-3 rounded-lg border-2 border-red-500/60 bg-red-500/10 p-3 text-xs" id="update-error">
            <p className="flex items-center gap-1.5 text-sm font-bold text-red-700 dark:text-red-400">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              Update not started
            </p>
            <p className="mt-1 text-neutral-800 dark:text-neutral-200">{error}</p>
            <p className="mt-1 text-neutral-600 dark:text-neutral-400">
              OnTheSpot keeps running with the current version. You can try again, check the update log below, or update by
              hand (close OnTheSpot, unpack the zip, replace the program files).
            </p>
          </div>
        )}
        {local?.last_result && !busy && phase === "idle" && !local.last_result.ok && (
          <p className="mt-2.5 flex items-start gap-1.5 text-xs text-amber-700 dark:text-amber-400">
            <Info className="h-4 w-4 shrink-0" />
            The last {local.last_result.source === "backup" ? "restore" : "update"} (v{local.last_result.from} → v
            {local.last_result.to}) did not complete; the previous files were put back.
          </p>
        )}

        {runtime?.supported && (
          <div className="mt-3">
            <button
              type="button"
              id="btn-update-log"
              onClick={() => void toggleLog()}
              className="inline-flex items-center gap-1.5 text-[11px] font-medium text-neutral-500 hover:text-neutral-800 dark:text-neutral-400 dark:hover:text-neutral-200"
            >
              <FileText className="h-3.5 w-3.5" />
              {logText === null ? "Show update log" : "Hide update log"}
            </button>
            {logText !== null && (
              <div className="mt-1.5">
                <pre
                  className="max-h-64 overflow-auto whitespace-pre-wrap break-all rounded-md border border-neutral-200 dark:border-neutral-800 bg-neutral-50 dark:bg-neutral-950 p-2 font-mono text-[10px] text-neutral-700 dark:text-neutral-300"
                  id="update-log-text"
                >
                  {logText}
                </pre>
                {logPath && <p className="mt-1 text-[10px] text-neutral-400 break-all">{logPath}</p>}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Online check: original project, information only */}
      <div className="mt-4 border-t border-neutral-200 dark:border-neutral-800 pt-4">
        <div className="flex items-center justify-between gap-3">
          <p className="flex items-center gap-1.5 text-xs font-bold text-neutral-800 dark:text-neutral-200">
            <Info className="h-4 w-4 text-neutral-500" />
            Original OnTheSpot project
          </p>
          <button
            type="button"
            id="btn-check-updates-now"
            onClick={() => void check(true)}
            disabled={checking}
            className={buttonSecondary}
          >
            <RefreshCw className={`h-3.5 w-3.5 ${checking ? "animate-spin" : ""}`} />
            {checking ? "Checking…" : "Check Now"}
          </button>
        </div>
        <div className="mt-2">
          {checking && !status ? (
            <p className="flex items-center gap-2 text-xs text-neutral-500 dark:text-neutral-400">
              <Loader2 className="h-4 w-4 animate-spin text-brand-500" />
              Checking the original project's releases…
            </p>
          ) : status?.error ? (
            <p className="text-xs text-neutral-500 dark:text-neutral-400">{status.error}</p>
          ) : (
            <div className="space-y-2" id="original-release">
              {status?.latest_version ? (
                <p className="text-xs text-neutral-700 dark:text-neutral-300">
                  Latest original release:{" "}
                  <span className="font-semibold">{String(status.latest_version).startsWith("v") ? status.latest_version : `v${status.latest_version}`}</span>
                  {status.prerelease ? <span className="ml-1 text-amber-700 dark:text-amber-400">(pre-release)</span> : null}
                  {status.published_at ? (
                    <span className="ml-1 text-neutral-500 dark:text-neutral-400">· {new Date(status.published_at).toLocaleDateString()}</span>
                  ) : null}
                </p>
              ) : null}
              {status?.update_available ? (
                <div className="rounded-lg border border-sky-500/30 bg-sky-500/10 p-3">
                  <p className="text-xs font-bold text-sky-800 dark:text-sky-300">
                    New original version available: v{String(status.latest_version).replace(/^v/i, "")}
                  </p>
                  <p className="mt-0.5 text-[11px] text-neutral-600 dark:text-neutral-400">
                    For information only. It does not contain the changes of this customised build, so it is not installed from
                    here.
                  </p>
                </div>
              ) : status?.latest_version ? (
                <p className="text-[11px] text-neutral-500 dark:text-neutral-400">
                  For information only – this build is based on the original and is updated through its own channel above.
                </p>
              ) : null}
              {releaseUrl && (
                <button type="button" id="btn-original-download" className={`${buttonSecondary} inline-flex`} onClick={() => void openExternal(releaseUrl)}>
                  <ExternalLink className="h-3.5 w-3.5" />
                  Download
                </button>
              )}
            </div>
          )}
          {checkedAt && (
            <p className="mt-2 text-[10px] text-neutral-400 dark:text-neutral-500">
              Last checked {checkedAt} · Repository: {status?.repository || "ots-downloader/onthespot"}
            </p>
          )}
        </div>
      </div>
    </section>
  );
};
