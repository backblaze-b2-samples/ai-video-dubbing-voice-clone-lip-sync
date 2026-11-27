"use client";

import { useState } from "react";
import { Play } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { usePreviewUrl } from "@/lib/queries";

/**
 * Inline player for one variant. The presigned URL is fetched only when the
 * user presses Play, so a page of variants does not mint a URL per video.
 */
export function VariantPlayer({
  objectKey,
  lipSynced,
  title,
  primary = false,
}: {
  objectKey: string;
  lipSynced: boolean;
  title: string;
  /** Filled button: the page's main action (a finished job's variant). */
  primary?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const { data, isLoading, error } = usePreviewUrl(objectKey, open);

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="secondary">AI-dubbed</Badge>
        <Badge variant="outline">{lipSynced ? "Lip-synced" : "Audio-only dub"}</Badge>
      </div>
      {!open ? (
        <Button type="button" variant={primary ? "default" : "outline"} size="sm" onClick={() => setOpen(true)}>
          <Play className="h-3.5 w-3.5" aria-hidden="true" />
          Play {title}
        </Button>
      ) : isLoading ? (
        <Skeleton className="aspect-video w-full max-w-xl" />
      ) : error || !data ? (
        <p className="text-sm text-destructive">Could not load the video.</p>
      ) : (
        <video
          src={data.url}
          controls
          preload="metadata"
          className="aspect-video w-full max-w-xl rounded-md border border-border bg-black"
          aria-label={`${title}, AI-dubbed`}
        />
      )}
    </div>
  );
}
