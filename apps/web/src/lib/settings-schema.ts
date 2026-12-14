import { z } from "zod";

import {
  LIP_SYNC_MODEL_IDS,
  TARGET_LANGUAGES,
  TRANSLATOR_OPTIONS,
  TTL_OPTIONS,
  type TranslatorId,
} from "@/lib/dubbing-options";
import { THEME_OPTIONS } from "@/lib/theme-preference";

/**
 * Validation for the Settings form (`components/settings/settings-form.tsx`).
 * Kept outside the component so the rules and messages are unit-tested
 * without rendering the form. See `docs/features/settings.md`.
 */
export const settingsSchema = z.object({
  theme: z.enum(THEME_OPTIONS),
  defaultLanguages: z
    .array(z.enum(TARGET_LANGUAGES))
    .min(1, "Pick at least one default language"),
  translator: z.enum(
    TRANSLATOR_OPTIONS.map((o) => o.value) as [TranslatorId, ...TranslatorId[]],
  ),
  lipSyncModel: z.enum(LIP_SYNC_MODEL_IDS),
  reviewLinkTtl: z
    .string()
    .refine(
      (v) => TTL_OPTIONS.some((o) => String(o.seconds) === v),
      "Pick one of the listed lifetimes",
    ),
});

export type SettingsValues = z.infer<typeof settingsSchema>;
