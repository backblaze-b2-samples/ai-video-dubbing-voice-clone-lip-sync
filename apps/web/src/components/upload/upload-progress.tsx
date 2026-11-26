"use client";

import { CheckCircle2, Loader2, XCircle } from "lucide-react";

import { Progress } from "@/components/ui/progress";

export type UploadPhase = "idle" | "uploading" | "done" | "error";

interface UploadProgressProps {
  filename: string;
  phase: UploadPhase;
  percent: number;
  error?: string | null;
}

/** One file's browser-to-B2 upload: progress bar plus a plain status line. */
export function UploadProgress({ filename, phase, percent, error }: UploadProgressProps) {
  if (phase === "idle") return null;
  return (
    <div className="space-y-1.5 rounded-md border border-border p-3" aria-live="polite">
      <div className="flex items-center gap-2 text-sm">
        {phase === "uploading" && (
          <Loader2 className="h-4 w-4 animate-spin text-primary" aria-hidden="true" />
        )}
        {phase === "done" && (
          <CheckCircle2 className="h-4 w-4 text-[var(--success)]" aria-hidden="true" />
        )}
        {phase === "error" && (
          <XCircle className="h-4 w-4 text-destructive" aria-hidden="true" />
        )}
        <span className="min-w-0 flex-1 truncate font-medium">{filename}</span>
        <span className="font-mono text-xs tabular-nums text-muted-foreground">
          {phase === "error" ? "failed" : `${percent}%`}
        </span>
      </div>
      <Progress value={phase === "error" ? 0 : percent} aria-label={`Upload of ${filename}`} />
      {phase === "uploading" && (
        <p className="text-xs text-muted-foreground">Uploading straight to Backblaze B2…</p>
      )}
      {error && <p className="text-xs text-destructive">{error}</p>}
    </div>
  );
}
