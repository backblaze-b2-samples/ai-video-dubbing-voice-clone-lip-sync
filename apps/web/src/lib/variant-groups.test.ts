import { describe, expect, it } from "vitest";
import type { FileMetadata } from "@ai-video-dubbing-voice-clone-lip-sync/shared";

import { groupVariants } from "./variant-groups";

function file(key: string, uploaded_at: string): FileMetadata {
  return {
    key,
    filename: key.split("/").pop() ?? key,
    folder: key.slice(0, key.lastIndexOf("/") + 1),
    size_bytes: 10,
    size_human: "10 B",
    content_type: "video/mp4",
    uploaded_at,
    url: null,
  };
}

describe("groupVariants", () => {
  it("groups by video, newest first, languages sorted, ignoring other keys", () => {
    const groups = groupVariants([
      file("dubbing/variants/old/fr.mp4", "2026-01-01T00:00:00Z"),
      file("dubbing/variants/new/fr.mp4", "2026-03-01T00:00:00Z"),
      file("dubbing/variants/new/es.mp4", "2026-02-01T00:00:00Z"),
      file("dubbing/variants/new/notes.txt", "2026-04-01T00:00:00Z"),
      file("dubbing/jobs/new/es/audio.wav", "2026-04-01T00:00:00Z"),
    ]);
    expect(groups.map((g) => g.videoId)).toEqual(["new", "old"]);
    expect(groups[0].files.map((f) => f.lang)).toEqual(["es", "fr"]);
  });
});
