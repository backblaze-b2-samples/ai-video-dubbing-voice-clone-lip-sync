import { describe, expect, it } from "vitest";

import {
  withQueuedState,
  DEFAULT_LIP_SYNC_MODEL,
  displayStageStatus,
  lipSyncSelection,
  firstFailedStage,
  isActive,
  languageLabel,
  LIPSYNC_QUALITY_NOTE,
  statusTone,
  TARGET_LANGUAGES,
  TRANSLATION_MODEL_DESCRIPTION,
  TRANSLATION_MODEL_LABEL,
  TRANSLATOR_OPTIONS,
  translatorLabel,
  TTL_OPTIONS,
  ttlLabel,
} from "./dubbing-options";

describe("lip sync selection", () => {
  const tbdub = { id: "tbdub-v1.1-student", available: true, reason: null } as const;
  const muse = { id: "musetalk-1.5", available: true, reason: null } as const;

  it("defaults new jobs to TBDub when ready", () => {
    const choice = lipSyncSelection([tbdub, muse], DEFAULT_LIP_SYNC_MODEL, true);
    expect(choice.model).toBe("tbdub-v1.1-student");
    expect(choice.enabled).toBe(true);
    expect(choice.qualityNote).toBeNull();
  });

  it("disables unavailable TBDub and selects MuseTalk with its quality warning", () => {
    const choice = lipSyncSelection(
      [{ ...tbdub, available: false, reason: "Install the runtime." }, muse],
      DEFAULT_LIP_SYNC_MODEL,
      true,
    );
    expect(choice.model).toBe("musetalk-1.5");
    expect(choice.enabled).toBe(true);
    expect(choice.options[0]).toMatchObject({
      value: "tbdub-v1.1-student", disabled: true, hint: "Install the runtime.",
    });
    expect(choice.qualityNote).toBe(LIPSYNC_QUALITY_NOTE);
  });

  it("preserves an available preference and hides the warning when off", () => {
    const choice = lipSyncSelection([tbdub, muse], "musetalk-1.5", false);
    expect(choice.model).toBe("musetalk-1.5");
    expect(choice.enabled).toBe(false);
    expect(choice.qualityNote).toBeNull();
  });

  it("disables lip sync when no model is ready", () => {
    const choice = lipSyncSelection([], DEFAULT_LIP_SYNC_MODEL, true);
    expect(choice.enabled).toBe(false);
    expect(choice.options.every((option) => option.disabled)).toBe(true);
  });
});

describe("dubbing options", () => {
  it("matches the API's language matrix", () => {
    expect([...TARGET_LANGUAGES]).toEqual(["en", "es", "fr", "zh", "ja", "ko"]);
  });

  it("labels languages, with auto-detect for an unset source", () => {
    expect(languageLabel("es")).toBe("Spanish");
    expect(languageLabel(null)).toBe("Auto-detect");
    expect(languageLabel("de")).toBe("DE");
  });

  it("offers TTLs inside the 7-day presign ceiling", () => {
    expect(TTL_OPTIONS.map((o) => o.label)).toEqual(["15 min", "1 h", "24 h", "7 days"]);
    expect(Math.max(...TTL_OPTIONS.map((o) => o.seconds))).toBe(604_800);
    expect(ttlLabel(3600)).toBe("1 h");
  });

  it("names the translator as the text translation model, separate from voice", () => {
    expect(TRANSLATION_MODEL_LABEL).toBe("Translation model");
    expect(TRANSLATION_MODEL_DESCRIPTION).toBe(
      "Translates the transcript text into each target language. Voice cloning and lip sync are separate stages.",
    );
  });

  it("labels a job's translation model by its display name", () => {
    expect(translatorLabel("m2m100-1.2b")).toBe("M2M100 1.2B (light)");
    expect(translatorLabel("unknown-model")).toBe("unknown-model");
  });

  it("shows the measured MADLAD peak and describes M2M100 as the lighter option", () => {
    expect(TRANSLATOR_OPTIONS.find((option) => option.value === "madlad400-3b-mt")?.hint)
      .toBe("Best quality. Peaked at 5.8 GiB on the reference GPU.");
    expect(TRANSLATOR_OPTIONS.find((option) => option.value === "m2m100-1.2b")?.hint)
      .toBe("Lighter translation model.");
  });

  it("warns that MuseTalk 1.5 lip sync quality is limited", () => {
    expect(LIPSYNC_QUALITY_NOTE).toMatch(/256x256/);
    expect(LIPSYNC_QUALITY_NOTE).toMatch(/limited/);
  });

  it("maps statuses to badge tones and polling", () => {
    expect(statusTone("refused")).toBe("destructive");
    expect(statusTone("succeeded")).toBe("default");
    expect(statusTone("stale")).toBe("outline");
    expect(isActive("succeeded", "running")).toBe(true);
    expect(isActive("partial", "idle")).toBe(false);
  });
});

const live = (stage: string | null, language: string | null, state = "running") => ({
  state,
  current_stage: stage,
  current_language: language,
});

describe("displayStageStatus", () => {
  it("shows the live current stage as running while the manifest still says pending", () => {
    const row = { stage: "translate", language: "es", status: "pending" };
    expect(displayStageStatus(row, live("translate", "es"))).toBe("running");
  });

  it("matches language-less stages", () => {
    const row = { stage: "transcribe", language: null, status: "pending" };
    expect(displayStageStatus(row, live("transcribe", null))).toBe("running");
  });

  it("leaves other rows, finished rows and idle jobs alone", () => {
    expect(displayStageStatus({ stage: "voice", language: "es", status: "pending" },
      live("translate", "es"))).toBe("pending");
    expect(displayStageStatus({ stage: "translate", language: "fr", status: "pending" },
      live("translate", "es"))).toBe("pending");
    expect(displayStageStatus({ stage: "translate", language: "es", status: "done" },
      live("translate", "es"))).toBe("done");
    expect(displayStageStatus({ stage: "translate", language: "es", status: "pending" },
      live("translate", "es", "idle"))).toBe("pending");
  });
});

describe("firstFailedStage", () => {
  it("returns the first failed stage, or undefined", () => {
    const stages = [
      { stage: "extract", status: "done" },
      { stage: "voice", language: "es", status: "failed", error: "boom" },
      { stage: "voice", language: "fr", status: "failed", error: "later" },
    ];
    expect(firstFailedStage(stages)?.error).toBe("boom");
    expect(firstFailedStage([{ stage: "extract", status: "done" }])).toBeUndefined();
  });
});

describe("withQueuedState", () => {
  it("shows a settled job as queued the moment Run or Re-render is pressed", () => {
    const view = {
      manifest: { status: "partial", video_id: "demo" },
      live: { state: "idle", progress: 1, stage_progress: 0.4, stage_detail: "frame 1/2" },
    };
    const queued = withQueuedState(view);
    expect(queued.manifest.status).toBe("queued");
    expect(queued.live.state).toBe("queued");
    expect(queued.live.stage_detail).toBeNull();
    expect(isActive(queued.manifest.status, queued.live.state)).toBe(true);
    expect(view.manifest.status).toBe("partial");
  });
});
