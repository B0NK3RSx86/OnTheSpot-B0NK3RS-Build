// Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
import { AlertTriangle, Check, Copy, X } from "lucide-react";
import React, { useState } from "react";

/**
 * macOS runs an app that still carries the download quarantine from a random
 * read-only copy ("App Translocation"). OnTheSpot then cannot be updated.
 * Shown as a banner on every page and inside the update section.
 */
export const TranslocationNotice: React.FC<{
  command: string;
  originalPath?: string;
  onDismiss?: () => void;
  id?: string;
}> = ({ command, originalPath, onDismiss, id }) => {
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(command);
    } catch {
      // Older browsers / no permission: select-and-copy fallback.
      const area = document.createElement("textarea");
      area.value = command;
      document.body.appendChild(area);
      area.select();
      try {
        document.execCommand("copy");
      } catch {
        /* the command stays visible to copy by hand */
      }
      area.remove();
    }
    setCopied(true);
    window.setTimeout(() => setCopied(false), 2500);
  };

  return (
    <div
      id={id}
      className="relative mb-5 rounded-xl border border-amber-500/50 bg-amber-500/10 p-4 text-xs text-neutral-700 dark:text-neutral-300"
    >
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Hide this notice"
          className="absolute right-3 top-3 text-neutral-400 hover:text-neutral-700 dark:hover:text-neutral-200"
        >
          <X className="h-4 w-4" />
        </button>
      )}
      <p className="flex items-center gap-2 pr-6 text-sm font-semibold text-amber-800 dark:text-amber-300">
        <AlertTriangle className="h-4 w-4 shrink-0" />
        OnTheSpot runs from a read-only copy – updates are not possible
      </p>
      <p className="mt-1.5 leading-relaxed">
        macOS starts apps that still carry the download lock from a temporary copy (App Translocation)
        {originalPath ? (
          <>
            {" "}
            – the app itself is in <span className="font-mono break-all">{originalPath}</span>
          </>
        ) : null}
        . Everything else works; only “Update from file” cannot replace the program. Fix it once:
      </p>
      <ol className="mt-2 list-decimal space-y-1 pl-5 leading-relaxed">
        <li>Quit OnTheSpot (“Quit” at the top right).</li>
        <li>Move OnTheSpot.app into your Applications folder (Programme).</li>
        <li>
          Open Terminal and run this command once:
          <span className="mt-1 flex flex-wrap items-center gap-2">
            <code className="rounded bg-neutral-900/90 px-2 py-1 font-mono text-[11px] text-neutral-100">{command}</code>
            <button
              type="button"
              onClick={() => void copy()}
              id={id ? `${id}-copy` : undefined}
              className="inline-flex items-center gap-1 rounded-md border border-amber-500/50 px-2 py-1 text-[11px] font-medium text-amber-800 hover:bg-amber-500/15 dark:text-amber-300"
            >
              {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? "Copied" : "Copy command"}
            </button>
          </span>
        </li>
        <li>Start OnTheSpot again from Applications.</li>
      </ol>
      <p className="mt-2 text-[11px] text-neutral-500 dark:text-neutral-400">
        Settings, accounts, queue and history stay as they are. Without administrator rights, put OnTheSpot.app in a folder
        you own (e.g. Documents) instead and use that path in the command.
      </p>
    </div>
  );
};
