/**
 * Dubbing defaults saved in this browser: they pre-fill the New job form and
 * the review-link dialog. There is no account system, so they live in
 * `localStorage`, namespaced by the app slug. Theme is not here: next-themes
 * owns it (see `theme-preference.ts`).
 */

import { APP_SLUG } from "@/lib/app-config";
import {
  DEFAULT_LIP_SYNC_MODEL,
  DEFAULT_TRANSLATOR,
  LIP_SYNC_OPTIONS,
  DEFAULT_TTL_SECONDS,
  TARGET_LANGUAGES,
  TRANSLATOR_OPTIONS,
  TTL_OPTIONS,
  type LipSyncModelId,
  type TargetLanguage,
  type TranslatorId,
} from "@/lib/dubbing-options";

export interface DubbingPreferences {
  defaultLanguages: TargetLanguage[];
  translator: TranslatorId;
  lipSyncModel: LipSyncModelId;
  reviewLinkTtl: number;
}

export const DUBBING_PREFERENCES_DEFAULTS: DubbingPreferences = {
  defaultLanguages: ["es", "fr"],
  translator: DEFAULT_TRANSLATOR,
  lipSyncModel: DEFAULT_LIP_SYNC_MODEL,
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

function readStored(): Record<string, unknown> | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(DUBBING_PREFERENCES_STORAGE_KEY);
    if (!raw) return null;
    const stored: unknown = JSON.parse(raw);
    return typeof stored === "object" && stored !== null
      ? (stored as Record<string, unknown>)
      : null;
  } catch {
    return null;
  }
}

/** Read stored preferences; any missing or invalid field falls back to its default. */
export function loadDubbingPreferences(): DubbingPreferences {
  const defaults = {
    ...DUBBING_PREFERENCES_DEFAULTS,
    defaultLanguages: [...DUBBING_PREFERENCES_DEFAULTS.defaultLanguages],
  };
  const s = readStored();
  if (!s) return defaults;
  const languages = Array.isArray(s.defaultLanguages)
    ? s.defaultLanguages.filter(isLanguage)
    : [];
  return {
    defaultLanguages: languages.length > 0 ? languages : defaults.defaultLanguages,
    translator: isTranslator(s.translator) ? s.translator : defaults.translator,
    lipSyncModel: LIP_SYNC_OPTIONS.find((option) => option.value === s.lipSyncModel)?.value ??
      defaults.lipSyncModel,
    reviewLinkTtl: isTtl(s.reviewLinkTtl) ? s.reviewLinkTtl : defaults.reviewLinkTtl,
  };
}

/** The default translator: the API's configured `TRANSLATOR`, else the app default. */
export function serverDefaultTranslator(serverTranslator?: string | null): TranslatorId {
  return isTranslator(serverTranslator) ? serverTranslator : DEFAULT_TRANSLATOR;
}

/**
 * The translator the New job form and Settings start on: the one this browser saved in
 * Settings, else the API's configured default (`TRANSLATOR`), else the app
 * default. A server started with `TRANSLATOR=m2m100-1.2b` therefore pre-selects
 * M2M100 until the user picks a translator in Settings.
 */
export function initialTranslator(serverTranslator?: string | null): TranslatorId {
  const saved = readStored()?.translator;
  if (isTranslator(saved)) return saved;
  return serverDefaultTranslator(serverTranslator);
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
