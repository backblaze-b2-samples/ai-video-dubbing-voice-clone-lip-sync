"use client";

import { useState } from "react";
import { Copy, Link2 } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { ApiError } from "@/lib/api-client";
import { languageLabel, TTL_OPTIONS, ttlLabel } from "@/lib/dubbing-options";
import { loadDubbingPreferences } from "@/lib/dubbing-preferences";
import { useReviewLinks } from "@/lib/queries";
import { formatDate } from "@/lib/utils";

/** Presigned review links per variant, with a TTL segmented control. */
export function ReviewLinksDialog({ videoId, disabled }: { videoId: string; disabled?: boolean }) {
  const [open, setOpen] = useState(false);
  const [ttl, setTtl] = useState(3600);
  const links = useReviewLinks();

  const create = () =>
    links.mutate(
      { videoId, ttl },
      { onError: (e) => toast.error(e instanceof ApiError ? e.message : "Could not create links") },
    );

  const copy = async (url: string) => {
    try {
      await navigator.clipboard.writeText(url);
      toast.success("Link copied");
    } catch {
      toast.error("Clipboard unavailable; select the link instead");
    }
  };

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        setOpen(o);
        if (o) setTtl(loadDubbingPreferences().reviewLinkTtl);
        else links.reset();
      }}
    >
      <DialogTrigger asChild>
        <Button type="button" size="sm" variant="outline" disabled={disabled}>
          <Link2 className="h-3.5 w-3.5" aria-hidden="true" />
          Review links
        </Button>
      </DialogTrigger>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>Review links</DialogTitle>
          <DialogDescription>
            Presigned links to each AI-dubbed variant. Anyone with a link can watch it
            until it expires; the bucket stays private.
          </DialogDescription>
        </DialogHeader>
        <div role="radiogroup" aria-label="Link lifetime" className="inline-flex rounded-md border border-border p-0.5">
          {TTL_OPTIONS.map((o) => (
            <button
              key={o.seconds}
              type="button"
              role="radio"
              aria-checked={ttl === o.seconds}
              onClick={() => setTtl(o.seconds)}
              className={`rounded px-3 py-1 text-sm transition-colors ${
                ttl === o.seconds ? "bg-primary text-primary-foreground" : "hover:bg-muted"
              }`}
            >
              {o.label}
            </button>
          ))}
        </div>
        <Button type="button" onClick={create} disabled={links.isPending}>
          {links.isPending ? "Creating…" : `Create links valid for ${ttlLabel(ttl)}`}
        </Button>
        {links.data && (
          <ul className="space-y-2">
            {links.data.map((link) => (
              <li key={link.language} className="space-y-1 rounded-md border border-border p-2">
                <div className="flex items-center justify-between gap-2 text-sm">
                  <span className="font-medium">
                    {languageLabel(link.language)} · {link.ai_label}
                    {link.lip_synced ? "" : " (audio-only dub)"}
                  </span>
                  <Button type="button" size="sm" variant="ghost" onClick={() => copy(link.url)}>
                    <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                    Copy
                  </Button>
                </div>
                <p className="truncate font-mono text-xs text-muted-foreground" title={link.url}>
                  {link.url}
                </p>
                <p className="text-xs text-muted-foreground">Expires {formatDate(link.expires_at)}</p>
              </li>
            ))}
          </ul>
        )}
      </DialogContent>
    </Dialog>
  );
}
