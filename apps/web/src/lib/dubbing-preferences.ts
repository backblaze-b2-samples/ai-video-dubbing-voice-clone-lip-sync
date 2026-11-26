/**
 * Dubbing defaults saved in this browser: they pre-fill the New job form and
 * the review-link dialog. There is no account system, so they live in
 * `localStorage`, namespaced by the app slug. Theme is not here: next-themes
 * owns it (see `theme-preference.ts`).
 */

import { APP_SLUG } from "@/lib/app-config";
import {
  DEFAULT_TRANSLATOR,
  DEFAULT_TTL_SECONDS,
  TARGET_LANGUAGES,
  TRANSLATOR_OPTIONS,
  TTL_OPTIONS,
  type TargetLanguage,
  type TranslatorId,
} from "@/lib/dubbing-options";

export interface DubbingPreferences {
  defaultLanguages: TargetLanguage[];
  translator: TranslatorId;
  reviewLinkTtl: number;
}

export const DUBBING_PREFERENCES_DEFAULTS: DubbingPreferences = {
  defaultLanguages: ["es", "fr"],
  translator: DEFAULT_TRANSLATOR,
  reviewLinkTtl: DEFAULT_TTL_SECONDS,
};

export const DUBBING_PREFERENCES_STORAGE_KEY = `${APP_SLUG}-dubbing-preferences`;

function isLanguage(value: unknown): value is TargetLanguage {
  return (
    typeof value === "string" &&
    (TARGET_LANGUAGES as readonly string[]).includes(value)
  );
}

function isTranslator(value: unknown): value is TranslatorId {
  return TRANSLATOR_OPTIONS.some((o) => o.value === value);
}

function isTtl(value: unknown): value is number {
  return TTL_OPTIONS.some((o) => o.seconds === value);
}

/** Read stored preferences; any missing or invalid field falls back to its default. */
export function loadDubbingPreferences(): DubbingPreferences {
  const defaults = {
    ...DUBBING_PREFERENCES_DEFAULTS,
    defaultLanguages: [...DUBBING_PREFERENCES_DEFAULTS.defaultLanguages],
  };
  if (typeof window === "undefined") return defaults;
  let stored: unknown;
  try {
    const raw = window.localStorage.getItem(DUBBING_PREFERENCES_STORAGE_KEY);
    if (!raw) return defaults;
    stored = JSON.parse(raw);
  } catch {
    return defaults;
  }
  if (typeof stored !== "object" || stored === null) return defaults;
  const s = stored as Record<string, unknown>;
  const languages = Array.isArray(s.defaultLanguages)
    ? s.defaultLanguages.filter(isLanguage)
    : [];
  return {
    defaultLanguages: languages.length > 0 ? languages : defaults.defaultLanguages,
    translator: isTranslator(s.translator) ? s.translator : defaults.translator,
    reviewLinkTtl: isTtl(s.reviewLinkTtl) ? s.reviewLinkTtl : defaults.reviewLinkTtl,
  };
}

/** Persist; returns false when storage is unavailable so the UI can say so. */
export function saveDubbingPreferences(values: DubbingPreferences): boolean {
  if (typeof window === "undefined") return false;
  try {
    window.localStorage.setItem(
      DUBBING_PREFERENCES_STORAGE_KEY,
      JSON.stringify(values),
    );
    return true;
  } catch {
    return false;
  }
}
