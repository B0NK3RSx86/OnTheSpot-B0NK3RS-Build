// Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
import { AlertTriangle, CheckCircle2, DatabaseBackup, Download, KeyRound, Upload } from "lucide-react";
import React, { useRef, useState } from "react";
import { exportTransfer, importTransfer, TransferError, TransferKind, TransferReport } from "../lib/api";

/** Diagnostics → Backup & Restore: export and import settings or a full backup. */

const MIN_PASSWORD = 10;

const buttonBase =
  "flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed";
const buttonPrimary = `${buttonBase} bg-brand-600 hover:bg-brand-700 text-white shadow-xs`;
const buttonSecondary = `${buttonBase} border border-neutral-300 dark:border-neutral-700 bg-white dark:bg-neutral-800 text-neutral-800 dark:text-neutral-200 hover:bg-neutral-50 dark:hover:bg-neutral-700`;
const inputClass =
  "w-full px-3 py-1.5 text-xs rounded-md border border-neutral-300 dark:border-neutral-700 bg-white dark:bg-neutral-900 text-neutral-900 dark:text-neutral-100 focus:outline-none focus:ring-1 focus:ring-neutral-400";

interface PendingImport {
  kind: TransferKind;
  fileName: string;
  document: Record<string, unknown>;
}

interface BackupRestorePanelProps {
  /** Called after a successful import so the app can reload settings and accounts. */
  onImported?: () => void;
}

const today = () => new Date().toISOString().slice(0, 10);

function download(document: unknown, fileName: string) {
  const blob = new Blob([JSON.stringify(document, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = window.document.createElement("a");
  link.href = url;
  link.download = fileName;
  window.document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const BackupRestorePanel: React.FC<BackupRestorePanelProps> = ({ onImported }) => {
  const [includeLogin, setIncludeLogin] = useState(false);
  const [password, setPassword] = useState("");
  const [passwordRepeat, setPasswordRepeat] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<TransferReport | null>(null);
  const [pending, setPending] = useState<PendingImport | null>(null);
  const [importPassword, setImportPassword] = useState("");
  const [importKind, setImportKind] = useState<TransferKind>("settings");
  const fileRef = useRef<HTMLInputElement>(null);

  const resetMessages = () => {
    setMessage(null);
    setError(null);
    setReport(null);
  };

  const passwordProblem = includeLogin
    ? password.length < MIN_PASSWORD
      ? `The password needs at least ${MIN_PASSWORD} characters.`
      : password !== passwordRepeat
        ? "The two passwords are not the same."
        : null
    : null;

  const runExport = async (kind: TransferKind) => {
    resetMessages();
    if (passwordProblem) {
      setError(passwordProblem);
      return;
    }
    setBusy(true);
    try {
      const document = await exportTransfer(kind, includeLogin, password);
      const suffix = includeLogin ? "-with-login-data" : "";
      download(document, `OnTheSpot-${kind}${suffix}-${today()}.json`);
      setMessage(
        `${kind === "settings" ? "Settings" : "Backup"} exported${includeLogin ? " with password-protected login data" : ""}.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "The export failed.");
    } finally {
      setBusy(false);
    }
  };

  const chooseFile = (kind: TransferKind) => {
    resetMessages();
    setPending(null);
    setImportPassword("");
    setImportKind(kind);
    if (fileRef.current) {
      fileRef.current.value = "";
      fileRef.current.click();
    }
  };

  const runImport = async (item: PendingImport, pass: string, skipLogin: boolean) => {
    setBusy(true);
    setError(null);
    try {
      // "Import settings" takes over only the settings, also from a backup file.
      const document =
        item.kind === "settings" ? { ...item.document, queue_history: undefined } : item.document;
      const result = await importTransfer(document, pass, skipLogin);
      setReport(result);
      setPending(null);
      setImportPassword("");
      onImported?.();
    } catch (err) {
      if (err instanceof TransferError && (err.code === "wrong_password" || err.code === "password_required")) {
        setError(err.message);
        setPending(item); // keep the password form open
      } else {
        setError(err instanceof Error ? err.message : "The import failed.");
        setPending(null);
      }
    } finally {
      setBusy(false);
    }
  };

  const onFileChosen = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    let document: Record<string, unknown>;
    try {
      const parsed = JSON.parse(await file.text());
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error();
      document = parsed;
    } catch {
      setError(`${file.name} is not an OnTheSpot settings or backup file.`);
      return;
    }
    const item = { kind: importKind, fileName: file.name, document };
    if (document.login_data) {
      setPending(item); // ask for the password first
    } else {
      await runImport(item, "", false);
    }
  };

  return (
    <section
      className="mt-6 rounded-xl border border-neutral-200 dark:border-neutral-800 bg-white dark:bg-neutral-900/60 p-5 shadow-xs"
      id="backup-restore"
    >
      <p className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-brand-600 dark:text-brand-400">
        <DatabaseBackup className="h-3.5 w-3.5" /> Backup & Restore
      </p>
      <h3 className="mt-1.5 text-base font-bold text-neutral-900 dark:text-neutral-100">Save and restore your setup</h3>
      <p className="mt-1 text-xs text-neutral-500 dark:text-neutral-400">
        Settings contain your preferences and download profiles; a backup also contains the download statistics. Files
        work on Windows and macOS – folders that do not exist on the other computer keep their local value.
      </p>

      {/* Export */}
      <div className="mt-4 border-t border-neutral-200 dark:border-neutral-800 pt-4">
        <p className="flex items-center gap-1.5 text-xs font-bold text-neutral-800 dark:text-neutral-200">
          <Download className="h-4 w-4 text-brand-600 dark:text-brand-400" />
          Export
        </p>
        <label className="mt-2 flex items-center gap-2 text-xs text-neutral-700 dark:text-neutral-300 cursor-pointer">
          <input
            type="checkbox"
            id="backup-include-login"
            checked={includeLogin}
            onChange={(e) => {
              setIncludeLogin(e.target.checked);
              setError(null);
            }}
          />
          Include login data (password protected)
        </label>
        {includeLogin && (
          <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2 max-w-xl">
            <input
              type="password"
              id="backup-password"
              className={inputClass}
              placeholder={`Password (at least ${MIN_PASSWORD} characters)`}
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            <input
              type="password"
              id="backup-password-repeat"
              className={inputClass}
              placeholder="Repeat password"
              autoComplete="new-password"
              value={passwordRepeat}
              onChange={(e) => setPasswordRepeat(e.target.value)}
            />
            <p className="sm:col-span-2 flex items-start gap-1.5 text-[11px] text-amber-700 dark:text-amber-400">
              <KeyRound className="h-3.5 w-3.5 shrink-0 mt-px" />
              The file then contains your accounts, encrypted with this password. Keep the file safe and remember the
              password – it cannot be recovered. Some services may still ask you to sign in again on another computer.
            </p>
          </div>
        )}
        <div className="mt-3 flex flex-wrap gap-2">
          <button type="button" id="btn-export-settings" className={buttonSecondary} disabled={busy} onClick={() => void runExport("settings")}>
            <Download className="h-3.5 w-3.5" /> Export settings
          </button>
          <button type="button" id="btn-export-backup" className={buttonSecondary} disabled={busy} onClick={() => void runExport("backup")}>
            <Download className="h-3.5 w-3.5" /> Export backup
          </button>
        </div>
      </div>

      {/* Import */}
      <div className="mt-4 border-t border-neutral-200 dark:border-neutral-800 pt-4">
        <p className="flex items-center gap-1.5 text-xs font-bold text-neutral-800 dark:text-neutral-200">
          <Upload className="h-4 w-4 text-brand-600 dark:text-brand-400" />
          Import
        </p>
        <p className="mt-1 text-[11px] text-neutral-500 dark:text-neutral-400">
          Choose a file exported here. Your accounts are never removed; imported ones are added.
        </p>
        <input ref={fileRef} type="file" accept=".json,application/json" className="hidden" id="backup-file-input" onChange={(e) => void onFileChosen(e)} />
        <div className="mt-3 flex flex-wrap gap-2">
          <button type="button" id="btn-import-settings" className={buttonSecondary} disabled={busy} onClick={() => chooseFile("settings")}>
            <Upload className="h-3.5 w-3.5" /> Import settings
          </button>
          <button type="button" id="btn-import-backup" className={buttonSecondary} disabled={busy} onClick={() => chooseFile("backup")}>
            <Upload className="h-3.5 w-3.5" /> Import backup
          </button>
        </div>

        {pending && (
          <div className="mt-3 rounded-lg border border-neutral-200 dark:border-neutral-800 p-3 max-w-xl" id="backup-import-password-form">
            <p className="text-xs text-neutral-700 dark:text-neutral-300">
              <span className="font-mono">{pending.fileName}</span> contains password-protected login data.
            </p>
            <input
              type="password"
              id="backup-import-password"
              className={`${inputClass} mt-2`}
              placeholder="Password of the file"
              autoComplete="current-password"
              value={importPassword}
              onChange={(e) => setImportPassword(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && importPassword) void runImport(pending, importPassword, false);
              }}
            />
            <div className="mt-2 flex flex-wrap gap-2">
              <button type="button" id="btn-import-with-login" className={buttonPrimary} disabled={busy || !importPassword} onClick={() => void runImport(pending, importPassword, false)}>
                Import
              </button>
              <button type="button" id="btn-import-without-login" className={buttonSecondary} disabled={busy} onClick={() => void runImport(pending, "", true)}>
                Import without login data
              </button>
              <button type="button" className={buttonSecondary} disabled={busy} onClick={() => { setPending(null); setError(null); }}>
                Cancel
              </button>
            </div>
          </div>
        )}
      </div>

      {message && (
        <p className="mt-3 flex items-center gap-1.5 text-xs text-emerald-700 dark:text-emerald-400" id="backup-message">
          <CheckCircle2 className="h-4 w-4" /> {message}
        </p>
      )}

      {report && (
        <div className="mt-3 rounded-lg border border-emerald-500/50 bg-emerald-500/10 p-3 text-xs" id="backup-report">
          <p className="flex items-center gap-1.5 text-sm font-bold text-emerald-700 dark:text-emerald-400">
            <CheckCircle2 className="h-4 w-4" /> {report.kind === "backup" ? "Backup" : "Settings"} imported
          </p>
          <ul className="mt-1 space-y-0.5 text-neutral-800 dark:text-neutral-200">
            <li>{report.applied} setting(s) taken over.</li>
            {report.history_restored && <li>Download statistics restored.</li>}
            {report.login_data === "restored" && (
              <li>
                Login data restored: {report.accounts_added} account(s) added, {report.accounts_replaced} updated – signing
                in again.
              </li>
            )}
            {report.login_data === "skipped" && <li>Login data was not imported.</li>}
          </ul>
          {report.skipped.length > 0 && (
            <div className="mt-2">
              <p className="font-semibold text-amber-700 dark:text-amber-400">
                Kept the value of this computer for (please check in Settings):
              </p>
              <ul className="mt-0.5 space-y-0.5 text-neutral-700 dark:text-neutral-300">
                {report.skipped.map((entry, index) => (
                  <li key={index} className="break-all">
                    <span className="font-mono">{entry.key}</span>
                    {entry.value ? (
                      <>
                        {" "}– <span className="font-mono">{entry.value}</span>
                      </>
                    ) : null}{" "}
                    {entry.reason}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {error && (
        <div className="mt-3 rounded-lg border-2 border-red-500/60 bg-red-500/10 p-3 text-xs" id="backup-error">
          <p className="flex items-center gap-1.5 text-sm font-bold text-red-700 dark:text-red-400">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            {error}
          </p>
        </div>
      )}
    </section>
  );
};
