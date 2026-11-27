"use client";

import { useState } from "react";
import { RefreshCw, Save } from "lucide-react";
import { toast } from "sonner";
import type {
  JobView,
  SpeechText,
  TranslationDoc,
} from "@ai-video-dubbing-voice-clone-lip-sync/shared";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { ApiError } from "@/lib/api-client";
import { languageLabel } from "@/lib/dubbing-options";
import { useEditTranslation, useRerender } from "@/lib/queries";
import { VariantPlayer } from "./variant-player";

function fmt(seconds: number) {
  const m = Math.floor(seconds / 60);
  return `${m}:${(seconds % 60).toFixed(1).padStart(4, "0")}`;
}

/**
 * One target language: its variant, the translation editor (pre-filled with
 * the saved segments, source text read-only beside each), and Re-render.
 */
export function LanguagePanel({ view, lang, busy }: { view: JobView; lang: string; busy: boolean }) {
  const m = view.manifest;
  const doc = view.translations[lang];
  const variant = m.variants.find((v) => v.language === lang);
  const stale = m.stages.some((s) => s.language === lang && s.status === "stale");
  // Remount the editor whenever the saved translation changes, so its drafts
  // always start from what is in B2.
  const docVersion =
    m.stages.find((s) => s.stage === "translate" && s.language === lang)?.sha256 ?? "none";
  const rerender = useRerender();
  const [dirty, setDirty] = useState(false);

  const rerun = () =>
    rerender.mutate(
      { videoId: m.video_id, lang },
      {
        onSuccess: () => toast.success(`Re-rendering ${languageLabel(lang)} only`),
        onError: (e) => toast.error(e instanceof ApiError ? e.message : "Re-render failed"),
      },
    );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <h3 className="text-sm font-semibold">{languageLabel(lang)}</h3>
          {doc?.edited && <Badge variant="outline">Edited</Badge>}
          {stale && <Badge variant="outline">Stale: re-render to update</Badge>}
        </div>
        <Button type="button" size="sm" variant="outline" onClick={rerun}
          disabled={busy || rerender.isPending || !doc || dirty}>
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Re-render {languageLabel(lang)}
        </Button>
      </div>

      {variant ? (
        <VariantPlayer
          objectKey={variant.key}
          lipSynced={variant.lip_synced}
          title={languageLabel(lang)}
          primary={!busy && !stale}
        />
      ) : (
        <p className="text-sm text-muted-foreground">No variant yet for this language.</p>
      )}

      {doc ? (
        <TranslationEditor
          key={docVersion}
          videoId={m.video_id}
          lang={lang}
          doc={doc}
          source={view.speech_text}
          busy={busy}
          onDirtyChange={setDirty}
        />
      ) : (
        <p className="text-sm text-muted-foreground">The translation appears after the translate stage.</p>
      )}
    </div>
  );
}

function TranslationEditor({
  videoId,
  lang,
  doc,
  source,
  busy,
  onDirtyChange,
}: {
  videoId: string;
  lang: string;
  doc: TranslationDoc;
  source: SpeechText | null;
  busy: boolean;
  onDirtyChange: (dirty: boolean) => void;
}) {
  const edit = useEditTranslation();
  const [drafts, setDrafts] = useState<Record<number, string>>(() =>
    Object.fromEntries(doc.segments.map((s) => [s.index, s.text])),
  );
  const changed = doc.segments.filter((s) => (drafts[s.index] ?? s.text).trim() !== s.text);

  const update = (index: number, text: string) => {
    const next = { ...drafts, [index]: text };
    setDrafts(next);
    onDirtyChange(doc.segments.some((s) => (next[s.index] ?? s.text).trim() !== s.text));
  };

  const save = () =>
    edit.mutate(
      {
        videoId,
        lang,
        edit: { segments: changed.map((s) => ({ index: s.index, text: drafts[s.index].trim() })) },
      },
      {
        onSuccess: () => {
          onDirtyChange(false);
          toast.success(`${languageLabel(lang)} translation saved; re-render to apply it`);
        },
        onError: (e) => toast.error(e instanceof ApiError ? e.message : "Save failed"),
      },
    );

  return (
    <div className="space-y-3">
      {doc.segments.map((seg) => (
        <div key={seg.index} className="grid gap-2 md:grid-cols-2">
          <div className="rounded-md border border-border bg-muted/40 p-2 text-sm">
            <span className="mr-2 font-mono text-xs text-muted-foreground">
              {fmt(seg.start)}–{fmt(seg.end)}
            </span>
            {source?.segments.find((s) => s.index === seg.index)?.text ?? ""}
          </div>
          <Textarea
            aria-label={`${languageLabel(lang)} segment ${seg.index + 1}`}
            value={drafts[seg.index] ?? seg.text}
            onChange={(e) => update(seg.index, e.target.value)}
            className="min-h-16 resize-y text-sm"
            disabled={busy}
          />
        </div>
      ))}
      <div className="flex justify-end">
        <Button type="button" size="sm" onClick={save} disabled={busy || edit.isPending || changed.length === 0}>
          <Save className="h-3.5 w-3.5" aria-hidden="true" />
          {edit.isPending ? "Saving…" : `Save ${changed.length || ""} edit${changed.length === 1 ? "" : "s"}`}
        </Button>
      </div>
    </div>
  );
}
