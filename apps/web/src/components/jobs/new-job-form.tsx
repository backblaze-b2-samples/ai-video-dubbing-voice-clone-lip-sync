"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { UserPlus } from "lucide-react";
import { toast } from "sonner";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Form,
  FormControl,
  FormDescription,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Dropzone } from "@/components/upload/dropzone";
import { UploadProgress } from "@/components/upload/upload-progress";
import { LipSyncModelOptions } from "./lip-sync-model-options";
import { TranslatorOptions } from "./translator-options";
import { useDirectUpload } from "@/components/upload/use-direct-upload";
import { ApiError, uploadSource } from "@/lib/api-client";
import {
  DEFAULT_LIP_SYNC_MODEL,
  MUSETALK_MODEL,
  TARGET_LANGUAGES,
  TRANSLATION_MODEL_DESCRIPTION,
  TRANSLATION_MODEL_LABEL,
  languageLabel,
  lipSyncSelection,
} from "@/lib/dubbing-options";
import {
  initialTranslator,
  loadDubbingPreferences,
  serverDefaultTranslator,
} from "@/lib/dubbing-preferences";
import { newJobSchema, type NewJobValues } from "@/lib/dubbing-schema";
import { useCreateJob, useModels, useSpeakers } from "@/lib/queries";
import { MAX_SOURCE_BYTES, SOURCE_VIDEO_TYPES } from "@/lib/upload-file-types";

const defaults: NewJobValues = {
  videoId: "",
  speakerId: "",
  targetLanguages: ["es", "fr"],
  sourceLang: "auto",
  translator: "madlad400-3b-mt",
  lipSync: true,
  lipSyncModel: DEFAULT_LIP_SYNC_MODEL,
};

export function NewJobForm() {
  const router = useRouter();
  const { data: models, isPending: modelsPending } = useModels();
  const { data: speakers = [], isLoading: speakersLoading } = useSpeakers();
  const consented = speakers.filter((s) => !s.revoked);
  const createJob = useCreateJob();
  const upload = useDirectUpload();
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const form = useForm<NewJobValues>({ resolver: zodResolver(newJobSchema), defaultValues: defaults });
  const availability = models?.lip_sync_models ??
    (models?.lipsync_available ? [{ id: MUSETALK_MODEL, available: true, reason: null }] : []);
  const [preferredModel, lipSyncOn] = useWatch({
    control: form.control,
    name: ["lipSyncModel", "lipSync"],
  });
  const lipSync = lipSyncSelection(availability, preferredModel, lipSyncOn);

  // Browser preferences are available after mount.
  useEffect(() => {
    const prefs = loadDubbingPreferences();
    form.setValue("targetLanguages", prefs.defaultLanguages);
    form.setValue("lipSyncModel", prefs.lipSyncModel);
  }, [form]);
  useEffect(() => {
    form.setValue("translator", initialTranslator(models?.translator));
  }, [form, models]);

  const busy = upload.phase === "uploading" || createJob.isPending;
  // A job needs a consented speaker; until one exists the form cannot submit.
  const noSpeaker = !speakersLoading && consented.length === 0;

  const onSubmit = async (values: NewJobValues) => {
    if (!file) {
      setFileError("Choose a source video");
      return;
    }
    try {
      const selection = lipSyncSelection(availability, values.lipSyncModel, values.lipSync);
      const sourceKey = await upload.start((p) => uploadSource(values.videoId, file, p));
      const view = await createJob.mutateAsync({
        video_id: values.videoId,
        source_key: sourceKey,
        speaker_id: values.speakerId,
        target_languages: values.targetLanguages,
        source_lang: values.sourceLang === "auto" ? null : values.sourceLang,
        translator: values.translator,
        lip_sync: selection.enabled,
        lip_sync_model: selection.model,
      });
      toast.success(`Job ${view.manifest.video_id} queued`);
      router.push(`/job?id=${encodeURIComponent(view.manifest.video_id)}`);
    } catch (e) {
      const message = e instanceof ApiError ? e.message : "Could not create the job";
      toast.error(message);
    }
  };

  return (
    <Form {...form}>
      <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-6">
        {noSpeaker && (
          <Alert variant="destructive">
            <UserPlus />
            <AlertTitle>Add a speaker before you start a job</AlertTitle>
            <AlertDescription>
              <p>
                A voice is cloned only from a reference sample with a signed consent record, and
                no consented speaker exists yet. Upload and dub stays disabled until you add one.
              </p>
              <Button asChild size="sm" className="mt-2">
                <Link href="/speakers">
                  <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
                  Add a speaker
                </Link>
              </Button>
            </AlertDescription>
          </Alert>
        )}
        <Card>
          <CardHeader className="border-b border-border px-5 py-4">
            <CardTitle className="card-title">Source</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 p-5">
            <FormField control={form.control} name="videoId" render={({ field }) => (
              <FormItem>
                <FormLabel>Video id</FormLabel>
                <FormControl>
                  <Input placeholder="demo-intro" autoComplete="off" className="max-w-sm font-mono" {...field} />
                </FormControl>
                <FormDescription>
                  Lowercase letters, digits and dashes. Names the job and its B2 prefix.
                </FormDescription>
                <FormMessage />
              </FormItem>
            )} />
            <div className="space-y-2">
              <Dropzone
                accept={SOURCE_VIDEO_TYPES}
                maxSize={MAX_SOURCE_BYTES}
                label="source video"
                hint="A 10 to 60 second clip with one speaker facing the camera for a first run (mp4, mov or webm)."
                selected={file}
                disabled={busy}
                onFileSelected={(f) => {
                  setFile(f);
                  setFileError(null);
                  upload.reset();
                }}
                onFileRejected={setFileError}
              />
              {fileError && <p className="text-sm text-destructive">{fileError}</p>}
              {file && (
                <UploadProgress filename={file.name} phase={upload.phase} percent={upload.percent} error={upload.error} />
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="border-b border-border px-5 py-4">
            <CardTitle className="card-title">Voice and languages</CardTitle>
          </CardHeader>
          <CardContent className="space-y-6 p-5">
            <FormField control={form.control} name="speakerId" render={({ field }) => (
              <FormItem>
                <FormLabel>Speaker</FormLabel>
                <Select onValueChange={field.onChange} value={field.value}>
                  <FormControl>
                    <SelectTrigger className="w-72">
                      <SelectValue placeholder="Pick a consented speaker" />
                    </SelectTrigger>
                  </FormControl>
                  <SelectContent>
                    {consented.map((s) => (
                      <SelectItem key={s.speaker_id} value={s.speaker_id}>
                        {s.display_name} ({s.speaker_id})
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <FormDescription>Only speakers with an active consent record are listed.</FormDescription>
                <FormMessage />
              </FormItem>
            )} />

            <FormField control={form.control} name="targetLanguages" render={({ field }) => (
              <FormItem>
                <FormLabel>Target languages</FormLabel>
                <div className="flex flex-wrap gap-4">
                  {(models?.languages ?? TARGET_LANGUAGES).map((lang) => (
                    <label key={lang} className="flex cursor-pointer items-center gap-2 text-sm">
                      <Checkbox
                        checked={field.value.includes(lang as NewJobValues["targetLanguages"][number])}
                        onCheckedChange={(checked) =>
                          field.onChange(
                            checked
                              ? [...field.value, lang]
                              : field.value.filter((v) => v !== lang),
                          )
                        }
                      />
                      {languageLabel(lang)}
                    </label>
                  ))}
                </div>
                <FormDescription>Spanish and French for a first run. Up to 6.</FormDescription>
                <FormMessage />
              </FormItem>
            )} />

            <FormField control={form.control} name="sourceLang" render={({ field }) => (
              <FormItem>
                <FormLabel>Source language</FormLabel>
                <Select onValueChange={field.onChange} value={field.value}>
                  <FormControl>
                    <SelectTrigger className="w-60"><SelectValue /></SelectTrigger>
                  </FormControl>
                  <SelectContent>
                    <SelectItem value="auto">Auto-detect</SelectItem>
                    {TARGET_LANGUAGES.map((lang) => (
                      <SelectItem key={lang} value={lang}>{languageLabel(lang)}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <FormDescription>Auto-detect lets Whisper pick the spoken language.</FormDescription>
                <FormMessage />
              </FormItem>
            )} />

            <FormField control={form.control} name="translator" render={({ field }) => (
              <FormItem>
                <FormLabel>{TRANSLATION_MODEL_LABEL}</FormLabel>
                <FormControl>
                  <TranslatorOptions
                    value={field.value}
                    onChange={field.onChange}
                    defaultId={serverDefaultTranslator(models?.translator)}
                  />
                </FormControl>
                <FormDescription>{TRANSLATION_MODEL_DESCRIPTION}</FormDescription>
                <FormMessage />
              </FormItem>
            )} />

            <FormField control={form.control} name="lipSync" render={({ field }) => (
              <FormItem className="flex flex-row items-center justify-between rounded-md border border-border p-3">
                <div className="space-y-0.5">
                  <FormLabel>Lip sync</FormLabel>
                  <FormDescription>
                    {modelsPending
                      ? "Checking model availability."
                      : lipSync.available
                        ? "Turn off to keep the original video with the dubbed audio."
                        : "No lip-sync model is available. Variants will be audio-only dubs."}
                  </FormDescription>
                </div>
                <FormControl>
                  <Switch checked={lipSync.enabled} onCheckedChange={field.onChange} disabled={!lipSync.available} />
                </FormControl>
              </FormItem>
            )} />
            <FormField control={form.control} name="lipSyncModel" render={({ field }) => (
              <FormItem>
                <FormLabel>Lip-sync model</FormLabel>
                <FormControl>
                  <LipSyncModelOptions options={lipSync.options} value={lipSync.model} onValueChange={field.onChange} />
                </FormControl>
                {lipSync.qualityNote && <FormDescription>{lipSync.qualityNote}</FormDescription>}
                <FormMessage />
              </FormItem>
            )} />
          </CardContent>
        </Card>

        <div className="flex flex-wrap items-center justify-end gap-2">
          {noSpeaker && (
            <p id="no-speaker-reason" className="text-sm text-muted-foreground">
              Add a consented speaker first.
            </p>
          )}
          <Button type="button" variant="outline" onClick={() => router.push("/")} disabled={busy}>
            Cancel
          </Button>
          <Button
            type="submit"
            disabled={busy || noSpeaker || modelsPending}
            aria-describedby={noSpeaker ? "no-speaker-reason" : undefined}
          >
            {upload.phase === "uploading" ? "Uploading…" : createJob.isPending ? "Creating…" : "Upload and dub"}
          </Button>
        </div>
      </form>
    </Form>
  );
}
