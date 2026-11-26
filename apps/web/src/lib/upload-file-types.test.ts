import { describe, expect, it } from "vitest";

import { REFERENCE_AUDIO_TYPES, SOURCE_VIDEO_TYPES } from "./upload-file-types";

// Mirrors SOURCE_TYPES / REFERENCE_TYPES in
// services/api/app/repo/dubbing_keys.py; fails loudly if either side drifts.
const BACKEND_SOURCE = ["video/mp4", "video/quicktime", "video/webm"];
const BACKEND_REFERENCE = ["audio/wav", "audio/x-wav", "audio/mpeg", "audio/mp4", "audio/x-m4a"];

describe("upload allow-lists", () => {
  it("cover exactly the backend types", () => {
    expect(new Set(Object.keys(SOURCE_VIDEO_TYPES))).toEqual(new Set(BACKEND_SOURCE));
    expect(new Set(Object.keys(REFERENCE_AUDIO_TYPES))).toEqual(new Set(BACKEND_REFERENCE));
  });

  it("map every type to dot-prefixed extensions", () => {
    for (const exts of [
      ...Object.values(SOURCE_VIDEO_TYPES),
      ...Object.values(REFERENCE_AUDIO_TYPES),
    ]) {
      expect(exts.length).toBeGreaterThan(0);
      expect(exts.every((e) => e.startsWith("."))).toBe(true);
    }
  });
});
