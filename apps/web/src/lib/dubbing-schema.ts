import { z } from "zod";

import {
  LIP_SYNC_MODEL_IDS,
  TARGET_LANGUAGES,
  TRANSLATOR_OPTIONS,
  type TranslatorId,
} from "@/lib/dubbing-options";

/**
 * Validation for the New job and New speaker forms. Mirrors the API's
 * Pydantic rules so mistakes surface before an upload starts; the API
 * re-validates everything.
 */

export const SLUG_PATTERN = /^[a-z0-9][a-z0-9-]{0,62}$/;
const slug = (what: string) =>
  z
    .string()
    .regex(
      SLUG_PATTERN,
      `${what} must be lowercase letters, digits and dashes (start with a letter or digit, max 63)`,
    );

export const newJobSchema = z.object({
  videoId: slug("Video id"),
  speakerId: z.string().min(1, "Pick a consented speaker"),
  targetLanguages: z
    .array(z.enum(TARGET_LANGUAGES))
    .min(1, "Pick at least one target language")
    .max(6),
  sourceLang: z.union([z.literal("auto"), z.enum(TARGET_LANGUAGES)]),
  translator: z.enum(
    TRANSLATOR_OPTIONS.map((o) => o.value) as [TranslatorId, ...TranslatorId[]],
  ),
  lipSync: z.boolean(),
  lipSyncModel: z.enum(LIP_SYNC_MODEL_IDS),
});
export type NewJobValues = z.infer<typeof newJobSchema>;

export const newSpeakerSchema = z.object({
  speakerId: slug("Speaker id"),
  displayName: z.string().trim().min(1, "Display name is required").max(120),
  consentStatement: z
    .string()
    .trim()
    .min(1, "Write the consent statement the speaker agreed to")
    .max(4000),
  signedBy: z.string().trim().min(1, "Who signed the consent?").max(200),
  signedAt: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "Use YYYY-MM-DD"),
  confirmConsent: z.literal(true, {
    error: "Confirm that you are the speaker or hold their written consent",
  }),
});
export type NewSpeakerValues = z.infer<typeof newSpeakerSchema>;

export const SUGGESTED_CONSENT_STATEMENT =
  "I agree that recordings of my voice may be used to create a synthetic copy of my " +
  "voice for AI dubbing of videos processed by this app, and that every result is " +
  "labelled as AI-dubbed. I can revoke this consent at any time.";

export function todayIso(now: Date = new Date()): string {
  return now.toISOString().slice(0, 10);
}
