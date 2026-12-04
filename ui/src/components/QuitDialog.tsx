// Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
import { Button } from "@astryxdesign/core/Button";
import { Loader2, Power, X } from "lucide-react";
import React, { useEffect, useState } from "react";
import { checkServerHealth, shutdownApp } from "../lib/api";

interface QuitDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Downloads currently running (downloading, converting, tagging …). */
  activeDownloads: number;
  waitingDownloads: number;
}

type Phase = "ask" | "stopping" | "waiting" | "closed" | "error";

/**
 * Quit OnTheSpot from the web UI. With running downloads the user chooses
 * between quitting now (they continue after the next start) and quitting once
 * they have finished. Afterwards the tab shows that OnTheSpot was closed
 * instead of a connection error.
 */
export const QuitDialog: React.FC<QuitDialogProps> = ({ open, onOpenChange, activeDownloads, waitingDownloads }) => {
  const [phase, setPhase] = useState<Phase>("ask");
  const [error, setError] = useState("");

  // Once a shutdown was requested, poll until the server is gone.
  useEffect(() => {
    if (phase !== "stopping" && phase !== "waiting") return;
    const timer = window.setInterval(async () => {
      const health = await checkServerHealth().catch(() => ({ status: "offline" as const }));
      if (health.status === "offline") setPhase("closed");
    }, 1000);
    return () => window.clearInterval(timer);
  }, [phase]);

  // Closed: OnTheSpot closes its own app window itself. In a normal browser
  // tab, try to close it; browsers allow that only for some tabs, otherwise
  // the "you can close this tab" page stays.
  useEffect(() => {
    if (phase !== "closed") return;
    const timer = window.setTimeout(() => {
      try {
        window.close();
      } catch {
        /* not allowed – the message below stays */
      }
    }, 600);
    return () => window.clearTimeout(timer);
  }, [phase]);

  const quit = async (mode: "now" | "after") => {
    setError("");
    try {
      await shutdownApp(mode);
      setPhase(mode === "after" && activeDownloads > 0 ? "waiting" : "stopping");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setPhase("error");
    }
  };

  if (phase === "closed") {
    return (
      <div className="fixed inset-0 z-[100] flex items-center justify-center bg-neutral-50 dark:bg-neutral-950 p-6" id="quit-closed">
        <div className="max-w-sm text-center space-y-3">
          <Power className="w-10 h-10 mx-auto text-neutral-400" />
          <h1 className="text-lg font-semibold text-neutral-900 dark:text-neutral-100">OnTheSpot has been closed</h1>
          <p className="text-sm text-neutral-500">
            Your download queue was saved and continues the next time you start OnTheSpot. You can close this tab now.
          </p>
        </div>
      </div>
    );
  }

  if (!open && phase === "ask") return null;

  const busy = phase === "stopping" || phase === "waiting";

  return (
    <div
      className="fixed inset-0 z-[90] flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs"
      onClick={(event) => {
        if (event.target === event.currentTarget && !busy) onOpenChange(false);
      }}
      id="quit-dialog-backdrop"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="quit-dialog-title"
        className="w-full max-w-md rounded-xl border border-neutral-200 dark:border-neutral-800 bg-white dark:bg-neutral-900 shadow-2xl"
      >
        <div className="flex items-start justify-between gap-3 border-b border-neutral-200 dark:border-neutral-800 p-4">
          <div className="flex items-center gap-2">
            <Power className="w-4 h-4 text-red-500" />
            <h2 id="quit-dialog-title" className="text-base font-semibold text-neutral-900 dark:text-neutral-100">
              Quit OnTheSpot
            </h2>
          </div>
          {!busy && (
            <button
              type="button"
              onClick={() => onOpenChange(false)}
              aria-label="Cancel"
              className="p-1 text-neutral-400 hover:text-neutral-700 dark:hover:text-neutral-200 rounded-lg cursor-pointer"
            >
              <X className="h-5 w-5" />
            </button>
          )}
        </div>

        <div className="p-4 space-y-3 text-sm text-neutral-600 dark:text-neutral-300">
          {phase === "stopping" && (
            <p className="flex items-center gap-2">
              <Loader2 className="w-4 h-4 animate-spin" /> Saving the queue and closing OnTheSpot…
            </p>
          )}
          {phase === "waiting" && (
            <p className="flex items-center gap-2">
              <Loader2 className="w-4 h-4 animate-spin" />
              Waiting for {activeDownloads} running download{activeDownloads === 1 ? "" : "s"} to finish, then OnTheSpot closes.
            </p>
          )}
          {(phase === "ask" || phase === "error") && (
            <>
              {activeDownloads > 0 ? (
                <p>
                  {activeDownloads} download{activeDownloads === 1 ? " is" : "s are"} still running
                  {waitingDownloads > 0 ? ` and ${waitingDownloads} waiting` : ""}. Interrupted and waiting tracks are saved and
                  continue the next time you start OnTheSpot.
                </p>
              ) : (
                <p>
                  {waitingDownloads > 0
                    ? `${waitingDownloads} track${waitingDownloads === 1 ? " is" : "s are"} waiting in the queue. They are saved and continue the next time you start OnTheSpot.`
                    : "OnTheSpot and its console window will close."}
                </p>
              )}
              {phase === "error" && <p className="text-red-500">{error}</p>}
            </>
          )}
        </div>

        {(phase === "ask" || phase === "error") && (
          <div className="flex flex-wrap justify-end gap-2 border-t border-neutral-200 dark:border-neutral-800 p-3">
            <Button variant="secondary" size="sm" label="Cancel" onClick={() => onOpenChange(false)} id="btn-quit-cancel" />
            {activeDownloads > 0 && (
              <Button
                variant="secondary"
                size="sm"
                label="Quit after running downloads"
                onClick={() => quit("after")}
                id="btn-quit-after"
              />
            )}
            <Button variant="primary" size="sm" label="Quit now" onClick={() => quit("now")} id="btn-quit-now" />
          </div>
        )}
      </div>
    </div>
  );
};
