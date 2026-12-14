import { zodResolver } from "@hookform/resolvers/zod";
import { describe, expect, it } from "vitest";

import { settingsSchema, type SettingsValues } from "@/lib/settings-schema";

const valid: SettingsValues = {
  theme: "dark",
  defaultLanguages: ["es", "fr"],
  translator: "m2m100-1.2b",
  lipSyncModel: "musetalk-1.5",
  reviewLinkTtl: "3600",
};

async function resolve(values: unknown) {
  return zodResolver(settingsSchema)(values as SettingsValues, undefined, {
    fields: {},
    shouldUseNativeValidation: false,
  });
}

describe("settingsSchema", () => {
  it("accepts a valid form through the resolver", async () => {
    const result = await resolve(valid);
    expect(result.errors).toEqual({});
    expect(result.values).toEqual(valid);
  });

  it("reports the custom messages", async () => {
    const result = await resolve({ ...valid, defaultLanguages: [], reviewLinkTtl: "42" });
    expect(result.errors.defaultLanguages?.message).toBe(
      "Pick at least one default language",
    );
    expect(result.errors.reviewLinkTtl?.message).toBe("Pick one of the listed lifetimes");
  });

  it("rejects values outside the option sets", () => {
    expect(settingsSchema.safeParse({ ...valid, theme: "sepia" }).success).toBe(false);
    expect(settingsSchema.safeParse({ ...valid, translator: "nllb" }).success).toBe(false);
    expect(settingsSchema.safeParse({ ...valid, lipSyncModel: "unknown" }).success).toBe(false);
    expect(settingsSchema.safeParse({ ...valid, defaultLanguages: ["de"] }).success).toBe(false);
  });
});
