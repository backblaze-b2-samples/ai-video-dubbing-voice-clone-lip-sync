"use client";

import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { AlertTriangle, Loader2, Play, Trash2, XCircle } from "lucide-react";
import { toast } from "sonner";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ApiError } from "@/lib/api-client";
import {
  firstFailedStage,
  isActive,
  languageLabel,
  STAGE_LABELS,
  statusTone,
  TRANSLATION_MODEL_LABEL,
  translatorLabel,
} from "@/lib/dubbing-options";
import { useDeleteJob, useJob, useRunJob } from "@/lib/queries";
import { LanguagePanel } from "./language-panel";
import { ReviewLinksDialog } from "./review-links-dialog";
import { StageTimeline } from "./stage-timeline";

export function JobDetail() {
  const videoId = useSearchParams().get("id");
  const router = useRouter();
  const { data: view, isLoading, error, refetch } = useJob(videoId);
  const run = useRunJob();
  const del = useDeleteJob();

  if (!videoId) {
    return <EmptyState title="No job selected" description="Open a job from the Jobs library." />;
  }
  if (isLoading) return <Skeleton className="h-64 w-full" />;
  if (error || !view) return <ErrorState error={error} onRetry={() => refetch()} />;

  const m = view.manifest;
  const busy = isActive(m.status, view.live.state);
  const done = m.stages.filter((s) => s.status === "done").length;
  const progress = Math.round((busy ? view.live.progress : done / m.stages.length) * 100);
  const failed = busy ? undefined : firstFailedStage(m.stages);

  const onRun = () =>
    run.mutate(m.video_id, {
      onSuccess: () => toast.success("Queued: finished stages will be skipped"),
      onError: (e) => toast.error(e instanceof ApiError ? e.message : "Run failed"),
    });
  const onDelete = () =>
    del.mutate(m.video_id, {
      onSuccess: (r) => {
        toast.success(`Deleted ${r.deleted_keys.length} objects`);
        router.push("/");
      },
      onError: (e) => toast.error(e instanceof ApiError ? e.message : "Delete failed"),
    });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={statusTone(m.status)} className="capitalize">{m.status}</Badge>
          <Badge variant="secondary">AI-dubbed</Badge>
          <span className="text-sm text-muted-foreground">
            Speaker <Link href="/speakers" className="underline">{m.speaker_id}</Link> ·{" "}
            {languageLabel(m.source_lang)} → {m.target_languages.map(languageLabel).join(", ")} ·{" "}
            {TRANSLATION_MODEL_LABEL}: {translatorLabel(m.translator)}
          </span>
        </div>
        <div className="flex flex-wrap gap-2">
          {/* A finished job's main action is reviewing its variant (the filled
              Play button in the language panel), so Run again is secondary. */}
          <Button
            type="button"
            size="sm"
            variant={m.status === "succeeded" ? "outline" : "default"}
            onClick={onRun}
            disabled={busy || run.isPending}
          >
            <Play className="h-3.5 w-3.5" aria-hidden="true" />
            {m.status === "succeeded" ? "Run again" : "Run / Resume"}
          </Button>
          <ReviewLinksDialog videoId={m.video_id} disabled={m.variants.length === 0} />
          <AlertDialog>
            <AlertDialogTrigger asChild>
              <Button type="button" size="sm" variant="outline" disabled={busy || del.isPending}>
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                Delete
              </Button>
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>Delete job {m.video_id}?</AlertDialogTitle>
                <AlertDialogDescription>
                  Deletes the source, every stage output, all language variants and the
                  manifest from B2. The speaker&apos;s consent record is kept.
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>Cancel</AlertDialogCancel>
                <AlertDialogAction onClick={onDelete} className={buttonVariants({ variant: "destructive" })}>
                  Delete job
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        </div>
      </div>

      <div className="space-y-1">
        {/* aria-valuenow/-text are passed here because the generated
            components/ui/progress.tsx does not forward `value` to the root. */}
        <Progress
          value={progress}
          aria-label="Job progress"
          aria-valuenow={progress}
          aria-valuetext={`${progress}%`}
        />
        <p className="flex items-center gap-1.5 text-xs text-muted-foreground" aria-live="polite">
          {busy && (
            <Loader2 className="h-3.5 w-3.5 animate-spin motion-reduce:animate-none" aria-hidden="true" />
          )}
          {busy
            ? `${view.live.state === "queued" ? "Queued" : "Running"}${
                view.live.current_stage
                  ? `: ${STAGE_LABELS[view.live.current_stage] ?? view.live.current_stage}${
                      view.live.current_language ? ` (${languageLabel(view.live.current_language)})` : ""
                    }`
                  : ""
              }${view.live.stage_detail ? ` · ${view.live.stage_detail}` : ""} · ${progress}%`
            : `${done} of ${m.stages.length} stages done`}
        </p>
      </div>

      {failed && (
        <Alert variant="destructive">
          <XCircle />
          <AlertTitle>
            {STAGE_LABELS[failed.stage] ?? failed.stage}
            {failed.language ? ` (${languageLabel(failed.language)})` : ""} failed
          </AlertTitle>
          <AlertDescription>
            <p className="break-words">{failed.error ?? "The stage stopped without a message."}</p>
            <p>
              Fix the cause, then press Run / Resume: finished stages are skipped and the job
              continues from this one.
            </p>
          </AlertDescription>
        </Alert>
      )}

      {m.warnings.length > 0 && (
        <Alert variant={m.status === "refused" || m.status === "failed" ? "destructive" : "default"}>
          <AlertTriangle />
          <AlertTitle>{m.status === "refused" ? "Refused by the consent gate" : "Notes"}</AlertTitle>
          <AlertDescription>
            <ul className="list-disc pl-4">
              {m.warnings.map((w) => <li key={w}>{w.replace(/^error: /, "")}</li>)}
            </ul>
          </AlertDescription>
        </Alert>
      )}

      <Card>
        <CardHeader className="border-b border-border px-5 py-4">
          <CardTitle className="card-title">Languages</CardTitle>
        </CardHeader>
        <CardContent className="p-5">
          <Tabs defaultValue={m.target_languages[0]}>
            <TabsList>
              {m.target_languages.map((lang) => (
                <TabsTrigger key={lang} value={lang}>{languageLabel(lang)}</TabsTrigger>
              ))}
            </TabsList>
            {m.target_languages.map((lang) => (
              <TabsContent key={lang} value={lang} className="pt-4">
                <LanguagePanel view={view} lang={lang} busy={busy} />
              </TabsContent>
            ))}
          </Tabs>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="border-b border-border px-5 py-4">
          <CardTitle className="card-title">Stages</CardTitle>
        </CardHeader>
        <CardContent className="p-5">
          <StageTimeline stages={m.stages} live={busy ? view.live : undefined} />
        </CardContent>
      </Card>

      <Collapsible>
        <CollapsibleTrigger asChild>
          <Button type="button" variant="ghost" size="sm">Show manifest JSON</Button>
        </CollapsibleTrigger>
        <CollapsibleContent>
          <pre className="mt-2 max-h-96 overflow-auto rounded-md border border-border bg-muted/40 p-3 text-xs">
            {JSON.stringify(m, null, 2)}
          </pre>
        </CollapsibleContent>
      </Collapsible>
    </div>
  );
}
