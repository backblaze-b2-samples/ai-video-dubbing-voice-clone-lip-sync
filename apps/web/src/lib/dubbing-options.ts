import type { LipSyncModelInfo } from "@ai-video-dubbing-voice-clone-lip-sync/shared";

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

/** The `translator` field picks a text translation model, not a voice. */
export const TRANSLATION_MODEL_LABEL = "Translation model";
export const TRANSLATION_MODEL_DESCRIPTION =
  "Translates the transcript text into each target language. Voice cloning and lip sync are separate stages.";

/** GPU memory figures are estimates: no per-model VRAM run has been recorded yet. */
export const TRANSLATOR_OPTIONS = [
  {
    value: "madlad400-3b-mt",
    label: "MADLAD-400 3B",
    hint: "Best quality; estimated to need a GPU with 16 GB or more (not yet measured).",
  },
  {
    value: "m2m100-1.2b",
    label: "M2M100 1.2B (light)",
    hint: "Lighter; estimated to fit a GPU with less than 16 GB (not yet measured).",
  },
] as const;
export type TranslatorId = (typeof TRANSLATOR_OPTIONS)[number]["value"];
/** Display name of a translation model id; an unknown id is shown as-is. */
export function translatorLabel(id: string): string {
  return TRANSLATOR_OPTIONS.find((o) => o.value === id)?.label ?? id;
}
/** Fallback only: the API's configured `TRANSLATOR` (from /models) is the default shown. */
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

/** Shown only when MuseTalk is selected and lip sync is on. */
export const LIPSYNC_QUALITY_NOTE =
  "Lip sync quality with this model is limited: MuseTalk 1.5 regenerates the mouth area at 256x256, so it looks visibly softer than the rest of the frame.";

export const LIP_SYNC_MODEL_IDS = ["tbdub-v1.1-student", "musetalk-1.5"] as const;
export type LipSyncModelId = (typeof LIP_SYNC_MODEL_IDS)[number];
export const [DEFAULT_LIP_SYNC_MODEL, MUSETALK_MODEL] = LIP_SYNC_MODEL_IDS;

export const LIP_SYNC_OPTIONS = [
  { value: DEFAULT_LIP_SYNC_MODEL, label: "TBDub V1.1 Student", hint: "Requires Linux and CUDA 12.8." },
  { value: MUSETALK_MODEL, label: "MuseTalk 1.5", hint: "Runs on CUDA or Apple MPS." },
] as const;

export function lipSyncSelection(
  availability: readonly LipSyncModelInfo[],
  preferred: LipSyncModelId,
  lipSync: boolean,
) {
  const options = LIP_SYNC_OPTIONS.map((option) => {
    const status = availability.find((entry) => entry.id === option.value);
    return {
      ...option,
      disabled: !status?.available,
      hint: status?.reason ?? option.hint,
    };
  });
  const available = options.filter((option) => !option.disabled);
  const model = available.find((option) => option.value === preferred)?.value ??
    available[0]?.value ?? preferred;
  const enabled = lipSync && available.length > 0;
  return {
    options,
    model,
    enabled,
    available: available.length > 0,
    qualityNote: enabled && model === MUSETALK_MODEL ? LIPSYNC_QUALITY_NOTE : null,
  };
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

interface StageLike {
  stage: string;
  language?: string | null;
  status: string;
  error?: string | null;
}
interface LiveLike {
  state: string;
  current_stage: string | null;
  current_language: string | null;
}

/**
 * The status a stage row shows. The worker's live status is the authority for
 * which stage is running right now, so the row it points at reads "running"
 * even before the manifest write that marks it lands in a poll.
 */
export function displayStageStatus(stage: StageLike, live?: LiveLike | null): string {
  if (
    live?.state === "running" &&
    live.current_stage === stage.stage &&
    (live.current_language ?? null) === (stage.language ?? null) &&
    stage.status !== "done" &&
    stage.status !== "failed"
  ) {
    return "running";
  }
  return stage.status;
}

/**
 * The job view to show the moment Run / Resume or Re-render is pressed: the
 * worker's state reads "queued" right away, so the spinner, the disabled
 * buttons and the 2 s polling start before the API call returns.
 */
export function withQueuedState<
  T extends { manifest: { status: string }; live: { state: string } },
>(view: T): T {
  return {
    ...view,
    manifest: { ...view.manifest, status: "queued" },
    live: { ...view.live, state: "queued", stage_progress: null, stage_detail: null },
  };
}

/** The first failed stage with its error, for the job page's failure alert. */
export function firstFailedStage<T extends StageLike>(stages: T[]): T | undefined {
  return stages.find((s) => s.status === "failed");
}
