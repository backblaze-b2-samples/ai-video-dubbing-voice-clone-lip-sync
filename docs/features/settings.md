<!-- last_verified: 2026-12-14 -->
# Feature: Settings

## Purpose
Set the defaults the dubbing screens open with (target languages, translation
model, lip-sync model, review-link lifetime) and the theme. There is no account system, so the
defaults are saved in this browser.

## Used By
- UI: `/settings` (`SettingsForm`); the saved values pre-fill the New job form and the Review links dialog
- API: `GET /models` provides the configured translation default
- Storage: `next-themes`' own key for Theme; `localStorage` (`<app-slug>-dubbing-preferences`) for the dubbing defaults

## Core Functions
- `apps/web/src/lib/dubbing-preferences.ts` — `DubbingPreferences`, `DUBBING_PREFERENCES_DEFAULTS`, `loadDubbingPreferences()`, `saveDubbingPreferences()`
- `apps/web/src/lib/dubbing-options.ts` — the option sets (`TARGET_LANGUAGES`, `TRANSLATOR_OPTIONS`, `TTL_OPTIONS`)
- `apps/web/src/lib/settings-schema.ts` — validation (zod), unit-tested in `settings-schema.test.ts`
- `apps/web/src/lib/theme-preference.ts` — `THEME_OPTIONS`, `normalizeTheme()`
- `apps/web/src/components/settings/settings-form.tsx` — the form (follows the starter kit's `settings-form.tsx` exemplar)

## Canonical Files
- Preference persistence pattern: `apps/web/src/lib/dubbing-preferences.ts`

## Inputs
- defaultLanguages: checkbox group of `en es fr zh ja ko` (at least one; default Spanish and French)
- The "Default translation model" radio group selects the model that translates transcript text. The MADLAD-400 3B option shows its measured peak of 5.8 GiB on the reference GPU. M2M100 1.2B is the lighter option. [Reference GPU results](../verification.md#results-on-the-reference-gpu)
- lipSyncModel: RadioGroup labelled "Default lip-sync model". Defaults to TBDub V1.1 Student. The New job form uses MuseTalk if the saved preference is unavailable and MuseTalk is available.
- reviewLinkTtl: Select, 15 min / 1 h / 24 h / 7 days (default 1 h)
- theme: `light | dark | system`

## Outputs
- Theme applied immediately and persisted by `next-themes`
- Dubbing defaults written to `localStorage`; a success toast, or a warning toast when the browser blocks storage

## Flow
- The form opens pre-filled: theme from `next-themes`, defaults from `localStorage`
- Save applies the theme and stores the defaults; New job and Review links read them the next time they open

## Edge Cases
- Corrupt or partial stored blob → each field falls back to its default
- Storage blocked → warning toast, theme still applied
- `next-themes` undefined during the first paint → the form waits before hydrating

## UX States
- Saved: success toast
- Storage blocked: warning toast
- Invalid: inline errors (no language selected, lifetime not in the list)

## Verification
- Test files: `apps/web/src/lib/dubbing-preferences.test.ts`, `apps/web/src/lib/settings-schema.test.ts`, `apps/web/src/lib/theme-preference.test.ts`
- Focused verify command: `pnpm test:web`
- Default pre-PR verify command: `pnpm verify`
- Pass criteria: preferences round-trip, invalid stored values fall back, blocked storage reports `false`

## Related Docs
- [App Workflows](../app-workflows.md)
- [ARCHITECTURE.md](../../ARCHITECTURE.md)
