// Part of OnTheSpot-B0NK3RS-Build by B0NK3RS (2026), based on OnTheSpot. Changes: see docs/CHANGELOG.md
import { FileAudio } from "lucide-react";
import React from "react";
import { DownloadProfile } from "../types";

const LOSSLESS = new Set(["flac", "alac", "wav", "aiff", "dj", "dj-hires"]);

/** MP3 is always encoded with a constant bitrate (libmp3lame -b:a). */
export function profileLabel(profile: DownloadProfile): string {
  const name = String(profile.name ?? profile.id);
  if (String(profile.format).toLowerCase() === "mp3" && !/\b(CBR|VBR)\b/i.test(name)) {
    return `${name} CBR`;
  }
  return name;
}

/** Short explanation for the selected output format. */
function formatHint(profile?: DownloadProfile): string {
  if (!profile) return "";
  const fmt = String(profile.format).toLowerCase();
  if (fmt === "original") {
    return "Saves each file exactly as the service delivers it: no conversion, no quality loss, fastest.";
  }
  if (fmt === "dj") {
    return "AIFF 16 bit / 44.1 kHz with tags and cover – plays on every Pioneer player. For stems in rekordbox: Preferences › Extensions › STEMS › prioritize sound quality. Lossless sources (Deezer, Qobuz, Tidal) separate cleanest.";
  }
  if (fmt === "dj-hires") {
    return "AIFF in the source resolution up to 24 bit / 96 kHz. 88.2/96 kHz only play on newer players (e.g. CDJ-3000, CDJ-2000NXS2, OPUS-QUAD, XDJ-AZ).";
  }
  if (fmt === "mp3") {
    const kbps = Number(profile.bitrate) > 0 ? Math.min(Number(profile.bitrate), 320) : 320;
    return `Constant bitrate (CBR) ${kbps} kbps${kbps === 320 ? " – the highest MP3 quality" : ""}. Files that already are MP3 (e.g. SoundCloud) are copied without re-encoding and keep their original bitrate.`;
  }
  if (LOSSLESS.has(fmt)) {
    return "Lossless keeps the source resolution (e.g. 24 bit / 96 kHz). Lossy sources such as Spotify, SoundCloud or YouTube only get bigger, not better.";
  }
  return "Best quality for this format. If the source already is this format, it is copied without re-encoding.";
}

interface FormatPickerProps {
  profiles: DownloadProfile[];
  activeProfileId: string;
  onSelect: (profileId: string) => void | Promise<void>;
  /** Show the explanation below the picker. */
  showHint?: boolean;
  id?: string;
}

/** Output format picker (download profiles), with best-quality presets. */
export const FormatPicker: React.FC<FormatPickerProps> = ({ profiles, activeProfileId, onSelect, showHint = true, id = "format-picker" }) => {
  const active = profiles.find((p) => p.id === activeProfileId) ?? profiles[0];
  const hint = formatHint(active);
  return (
    <div className="space-y-1 min-w-0">
      <label htmlFor={id} className="flex items-center gap-2 text-xs text-neutral-500 min-w-0">
        <FileAudio className="w-3.5 h-3.5 shrink-0" />
        <span className="font-medium shrink-0">Target Format:</span>
        <select
          id={id}
          value={active?.id ?? ""}
          onChange={(e) => onSelect(e.target.value)}
          className="min-w-0 max-w-full rounded-md border border-neutral-200 dark:border-neutral-700 bg-white dark:bg-neutral-900 text-neutral-800 dark:text-neutral-200 px-2 py-1 text-xs cursor-pointer"
        >
          {profiles.map((p) => (
            <option key={p.id} value={p.id}>
              {profileLabel(p)}
            </option>
          ))}
        </select>
      </label>
      {showHint && hint && <p className="text-[11px] leading-snug text-neutral-500 max-w-2xl">{hint} Applies to downloads you add from now on.</p>}
    </div>
  );
};
