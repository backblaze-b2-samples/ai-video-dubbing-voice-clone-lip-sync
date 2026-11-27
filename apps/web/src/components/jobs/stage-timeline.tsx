"use client";

import type { LiveStatus, StageRecord } from "@ai-video-dubbing-voice-clone-lip-sync/shared";
import { Loader2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  displayStageStatus,
  languageLabel,
  STAGE_LABELS,
  statusTone,
} from "@/lib/dubbing-options";
import { humanizeBytes } from "@/lib/utils";

/** The manifest's stage records: output, checksum, model, revision, license. */
export function StageTimeline({ stages, live }: { stages: StageRecord[]; live?: LiveStatus }) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Stage</TableHead>
          <TableHead>Status</TableHead>
          <TableHead>Model</TableHead>
          <TableHead>License</TableHead>
          <TableHead className="text-right">Output</TableHead>
          <TableHead className="text-right">Seconds</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {stages.map((s) => {
          const status = displayStageStatus(s, live);
          return (
          <TableRow
            key={`${s.stage}-${s.language ?? "all"}`}
            aria-current={status === "running" ? "step" : undefined}
          >
            <TableCell className="text-sm">
              {STAGE_LABELS[s.stage] ?? s.stage}
              {s.language && (
                <span className="text-muted-foreground"> · {languageLabel(s.language)}</span>
              )}
              {s.error && <p className="mt-1 max-w-md text-xs text-destructive">{s.error}</p>}
            </TableCell>
            <TableCell>
              <Badge variant={statusTone(status)} className="capitalize">
                {status === "running" && (
                  <Loader2 className="h-3 w-3 animate-spin motion-reduce:animate-none" aria-hidden="true" />
                )}
                {status}
              </Badge>
              {status === "running" && typeof live?.stage_progress === "number" && (
                <p className="mt-1 text-xs tabular-nums text-muted-foreground">
                  {Math.round(live.stage_progress * 100)}%
                  {live.stage_detail ? ` · ${live.stage_detail}` : ""}
                </p>
              )}
            </TableCell>
            <TableCell className="text-xs">
              {s.model ?? "—"}
              {s.model_revision && (
                <span
                  className="block font-mono text-muted-foreground"
                  title={s.model_revision}
                >
                  {s.model_revision.split("+").map((r) => r.slice(0, 10)).join(" + ")}
                </span>
              )}
            </TableCell>
            <TableCell className="text-xs">{s.model_license ?? "—"}</TableCell>
            <TableCell className="text-right text-xs">
              {typeof s.size_bytes === "number" ? humanizeBytes(s.size_bytes) : "—"}
              {s.sha256 && (
                <span className="block font-mono text-muted-foreground" title={s.sha256}>
                  sha256 {s.sha256.slice(0, 10)}
                </span>
              )}
            </TableCell>
            <TableCell className="text-right font-mono text-xs tabular-nums">
              {typeof s.seconds === "number" ? s.seconds.toFixed(1) : "—"}
            </TableCell>
          </TableRow>
          );
        })}
      </TableBody>
    </Table>
  );
}
