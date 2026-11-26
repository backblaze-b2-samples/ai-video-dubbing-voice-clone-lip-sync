"use client";

import { useCallback, useState } from "react";

import { ApiError } from "@/lib/api-client";
import type { UploadPhase } from "./upload-progress";

/**
 * Progress state for one direct browser-to-B2 upload. `start` takes an
 * uploader from `lib/api-client` (`uploadSource` / `uploadReference`) and
 * resolves to the stored object key, or throws after recording the error.
 */
export function useDirectUpload() {
  const [phase, setPhase] = useState<UploadPhase>("idle");
  const [percent, setPercent] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const start = useCallback(
    async (upload: (onProgress: (p: number) => void) => Promise<string>) => {
      setPhase("uploading");
      setPercent(0);
      setError(null);
      try {
        const key = await upload(setPercent);
        setPercent(100);
        setPhase("done");
        return key;
      } catch (e) {
        setPhase("error");
        setError(e instanceof ApiError ? e.message : "Upload failed");
        throw e;
      }
    },
    [],
  );

  const reset = useCallback(() => {
    setPhase("idle");
    setPercent(0);
    setError(null);
  }, []);

  return { phase, percent, error, start, reset };
}
