/**
 * Finite option sets for the dubbing forms. The API is the authority (it
 * rejects anything else); these lists give the UI selectors and labels.
 * `GET /models` returns the live language list, which the forms prefer.
 */

export const TARGET_LANGUAGES = ["en", "es", "fr", "zh", "ja", "ko"] as const;
export type TargetLanguage = (typeof TARGET_LANGUAGES)[number];

export const LANGUAGE_LABELS: Record<string, string> = {
  en: "English",
  es: "Spanish",
  fr: "French",
  zh: "Chinese",
  ja: "Japanese",
  ko: "Korean",
};

export function languageLabel(code: string | null | undefined): string {
  if (!code) return "Auto-detect";
  return LANGUAGE_LABELS[code] ?? code.toUpperCase();
}

export const TRANSLATOR_OPTIONS = [
  {
    value: "madlad400-3b-mt",
    label: "MADLAD-400 3B",
    hint: "Default. Best quality; wants a 16 GB+ GPU.",
  },
  {
    value: "m2m100-1.2b",
    label: "M2M100 1.2B (light)",
    hint: "Use it if your GPU has less than 16 GB.",
  },
] as const;
export type TranslatorId = (typeof TRANSLATOR_OPTIONS)[number]["value"];
export const DEFAULT_TRANSLATOR: TranslatorId = "madlad400-3b-mt";

export const TTL_OPTIONS = [
  { seconds: 900, label: "15 min" },
  { seconds: 3600, label: "1 h" },
  { seconds: 86_400, label: "24 h" },
  { seconds: 604_800, label: "7 days" },
] as const;
export const DEFAULT_TTL_SECONDS = 3600;

export function ttlLabel(seconds: number): string {
  return TTL_OPTIONS.find((o) => o.seconds === seconds)?.label ?? `${seconds} s`;
}

export const STAGE_LABELS: Record<string, string> = {
  extract: "Extract audio",
  transcribe: "Transcribe",
  translate: "Translate",
  voice: "Voice",
  lipsync: "Lip sync",
};

export type StatusTone = "default" | "secondary" | "destructive" | "outline";

/** Badge variant per job/stage status. */
export function statusTone(status: string): StatusTone {
  switch (status) {
    case "succeeded":
    case "done":
      return "default";
    case "failed":
    case "refused":
      return "destructive";
    case "running":
    case "queued":
      return "secondary";
    default:
      return "outline";
  }
}

/** True while the job still has work in flight, so the UI keeps polling. */
export function isActive(status: string, liveState?: string): boolean {
  return (
    status === "queued" ||
    status === "running" ||
    liveState === "queued" ||
    liveState === "running"
  );
}
