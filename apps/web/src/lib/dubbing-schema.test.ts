import { describe, expect, it } from "vitest";

import { newJobSchema, newSpeakerSchema, todayIso } from "./dubbing-schema";

const job = {
  videoId: "demo-intro",
  speakerId: "host-1",
  targetLanguages: ["es", "fr"],
  sourceLang: "auto",
  translator: "madlad400-3b-mt",
  lipSync: true,
  lipSyncModel: "tbdub-v1.1-student",
};

const speaker = {
  speakerId: "host-1",
  displayName: "Host One",
  consentStatement: "I agree.",
  signedBy: "Host One",
  signedAt: "2026-11-26",
  confirmConsent: true,
};

describe("newJobSchema", () => {
  it("accepts a valid job", () => {
    expect(newJobSchema.safeParse(job).success).toBe(true);
  });

  it.each([
    ["videoId", "Demo Intro"],
    ["targetLanguages", []],
    ["targetLanguages", ["de"]],
    ["translator", "nllb-200"],
    ["lipSyncModel", "unknown"],
    ["sourceLang", "xx"],
  ])("rejects %s=%j", (field, value) => {
    expect(newJobSchema.safeParse({ ...job, [field]: value }).success).toBe(false);
  });
});

describe("newSpeakerSchema", () => {
  it("accepts a complete consent record", () => {
    expect(newSpeakerSchema.safeParse(speaker).success).toBe(true);
  });

  it("requires the consent checkbox", () => {
    const result = newSpeakerSchema.safeParse({ ...speaker, confirmConsent: false });
    expect(result.success).toBe(false);
  });

  it.each(["consentStatement", "signedBy", "displayName"])(
    "rejects a blank %s",
    (field) => {
      expect(newSpeakerSchema.safeParse({ ...speaker, [field]: "   " }).success).toBe(false);
    },
  );

  it("formats today as YYYY-MM-DD", () => {
    expect(todayIso(new Date("2026-11-26T12:00:00Z"))).toBe("2026-11-26");
  });
});
