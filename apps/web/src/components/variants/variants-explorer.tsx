"use client";

import Link from "next/link";
import { Film } from "lucide-react";
import type { FileMetadata } from "@ai-video-dubbing-voice-clone-lip-sync/shared";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Skeleton } from "@/components/ui/skeleton";
import { ReviewLinksDialog } from "@/components/jobs/review-links-dialog";
import { VariantPlayer } from "@/components/jobs/variant-player";
import { languageLabel } from "@/lib/dubbing-options";
import { useFiles, useJob } from "@/lib/queries";
import { humanizeBytes } from "@/lib/utils";
import { groupVariants } from "@/lib/variant-groups";

export const VARIANTS_PREFIX = "dubbing/variants/";

/** Asset explorer scoped to `dubbing/variants/`, grouped by source video. */
export function VariantsExplorer() {
  const { data: files = [], isLoading, error, refetch } = useFiles(VARIANTS_PREFIX, 1000);
  const groups = groupVariants(files);

  if (isLoading) return <Skeleton className="h-48 w-full" />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  if (groups.length === 0) {
    return (
      <EmptyState
        icon={Film}
        title="No variants yet"
        description="Language variants appear here once a dubbing job finishes."
      />
    );
  }
  return (
    <div className="grid gap-6 xl:grid-cols-2">
      {groups.map((g) => (
        <VariantGroup key={g.videoId} videoId={g.videoId} files={g.files} />
      ))}
    </div>
  );
}

function VariantGroup({ videoId, files }: { videoId: string; files: { lang: string; file: FileMetadata }[] }) {
  const { data: view } = useJob(videoId);
  const records = view?.manifest.variants ?? [];
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between gap-2 border-b border-border px-5 py-4">
        <CardTitle className="card-title font-mono">
          <Link href={`/job?id=${encodeURIComponent(videoId)}`} className="underline-offset-4 hover:underline">
            {videoId}
          </Link>
        </CardTitle>
        <ReviewLinksDialog videoId={videoId} disabled={!view} />
      </CardHeader>
      <CardContent className="space-y-5 p-5">
        {files.map(({ lang, file }) => (
          <div key={file.key} className="space-y-1">
            <p className="text-sm font-medium">
              {languageLabel(lang)}{" "}
              <span className="text-xs text-muted-foreground">· {humanizeBytes(file.size_bytes)}</span>
            </p>
            <VariantPlayer
              objectKey={file.key}
              lipSynced={records.find((r) => r.language === lang)?.lip_synced ?? false}
              title={`${videoId} ${languageLabel(lang)}`}
            />
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
