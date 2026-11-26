import { describe, expect, it } from "vitest";

import {
  isActive,
  languageLabel,
  statusTone,
  TARGET_LANGUAGES,
  TTL_OPTIONS,
  ttlLabel,
} from "./dubbing-options";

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

  it("maps statuses to badge tones and polling", () => {
    expect(statusTone("refused")).toBe("destructive");
    expect(statusTone("succeeded")).toBe("default");
    expect(statusTone("stale")).toBe("outline");
    expect(isActive("succeeded", "running")).toBe(true);
    expect(isActive("partial", "idle")).toBe(false);
  });
});
