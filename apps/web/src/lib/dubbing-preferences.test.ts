import { afterEach, describe, expect, it, vi } from "vitest";

import {
  DUBBING_PREFERENCES_DEFAULTS,
  DUBBING_PREFERENCES_STORAGE_KEY,
  initialTranslator,
  loadDubbingPreferences,
  saveDubbingPreferences,
  serverDefaultTranslator,
} from "./dubbing-preferences";

function installStorage(): Record<string, string> {
  const store: Record<string, string> = {};
  vi.stubGlobal("window", {
    localStorage: {
      getItem: (k: string) => (k in store ? store[k] : null),
      setItem: (k: string, v: string) => {
        store[k] = v;
      },
      removeItem: (k: string) => {
        delete store[k];
      },
    },
  });
  return store;
}

afterEach(() => vi.unstubAllGlobals());

describe("dubbing preferences", () => {
  it("defaults to Spanish and French, MADLAD and a 1 h link", () => {
    expect(loadDubbingPreferences()).toEqual(DUBBING_PREFERENCES_DEFAULTS);
    expect(DUBBING_PREFERENCES_DEFAULTS).toEqual({
      defaultLanguages: ["es", "fr"],
      translator: "madlad400-3b-mt",
      lipSyncModel: "tbdub-v1.1-student",
      reviewLinkTtl: 3600,
    });
  });

  it("round-trips a saved set", () => {
    installStorage();
    const values = {
      defaultLanguages: ["ja" as const],
      translator: "m2m100-1.2b" as const,
      lipSyncModel: "musetalk-1.5" as const,
      reviewLinkTtl: 86_400,
    };
    expect(saveDubbingPreferences(values)).toBe(true);
    expect(loadDubbingPreferences()).toEqual(values);
  });

  it("falls back field by field on invalid values", () => {
    const store = installStorage();
    store[DUBBING_PREFERENCES_STORAGE_KEY] = JSON.stringify({
      defaultLanguages: ["xx"],
      translator: "nllb",
      lipSyncModel: "unknown",
      reviewLinkTtl: 12,
    });
    expect(loadDubbingPreferences()).toEqual(DUBBING_PREFERENCES_DEFAULTS);
  });

  it("survives corrupt JSON and blocked storage", () => {
    const store = installStorage();
    store[DUBBING_PREFERENCES_STORAGE_KEY] = "{nope";
    expect(loadDubbingPreferences()).toEqual(DUBBING_PREFERENCES_DEFAULTS);
    vi.stubGlobal("window", {
      localStorage: {
        getItem: () => null,
        setItem: () => {
          throw new Error("QuotaExceededError");
        },
      },
    });
    expect(saveDubbingPreferences(DUBBING_PREFERENCES_DEFAULTS)).toBe(false);
  });
});

describe("initialTranslator", () => {
  it("follows the server's configured translator when none is saved", () => {
    installStorage();
    expect(initialTranslator("m2m100-1.2b")).toBe("m2m100-1.2b");
    expect(initialTranslator("unknown")).toBe("madlad400-3b-mt");
    expect(initialTranslator(undefined)).toBe("madlad400-3b-mt");
  });

  it("prefers a translator saved in Settings", () => {
    const store = installStorage();
    store[DUBBING_PREFERENCES_STORAGE_KEY] = JSON.stringify({ translator: "madlad400-3b-mt" });
    expect(initialTranslator("m2m100-1.2b")).toBe("madlad400-3b-mt");
  });
});

describe("serverDefaultTranslator", () => {
  it("is the API's configured translator, else MADLAD", () => {
    expect(serverDefaultTranslator("m2m100-1.2b")).toBe("m2m100-1.2b");
    expect(serverDefaultTranslator(undefined)).toBe("madlad400-3b-mt");
    expect(serverDefaultTranslator("nllb")).toBe("madlad400-3b-mt");
  });
});
