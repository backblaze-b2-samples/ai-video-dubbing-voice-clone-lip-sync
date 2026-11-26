"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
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
import { Textarea } from "@/components/ui/textarea";
import { Dropzone } from "@/components/upload/dropzone";
import { UploadProgress } from "@/components/upload/upload-progress";
import { useDirectUpload } from "@/components/upload/use-direct-upload";
import { ApiError, uploadReference } from "@/lib/api-client";
import {
  newSpeakerSchema,
  SUGGESTED_CONSENT_STATEMENT,
  todayIso,
  type NewSpeakerValues,
} from "@/lib/dubbing-schema";
import { useCreateSpeaker } from "@/lib/queries";
import { MAX_REFERENCE_BYTES, REFERENCE_AUDIO_TYPES } from "@/lib/upload-file-types";

type FormValues = Omit<NewSpeakerValues, "confirmConsent"> & { confirmConsent: boolean };

export function NewSpeakerForm({ onCreated }: { onCreated?: () => void }) {
  const create = useCreateSpeaker();
  const upload = useDirectUpload();
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const form = useForm<FormValues>({
    resolver: zodResolver(newSpeakerSchema) as never,
    defaultValues: {
      speakerId: "",
      displayName: "",
      consentStatement: "",
      signedBy: "",
      signedAt: todayIso(),
      confirmConsent: false,
    },
  });
  const busy = upload.phase === "uploading" || create.isPending;

  const onSubmit = async (values: FormValues) => {
    if (!file) {
      setFileError("Choose the reference sample");
      return;
    }
    try {
      const referenceKey = await upload.start((p) => uploadReference(values.speakerId, file, p));
      await create.mutateAsync({
        speaker_id: values.speakerId,
        display_name: values.displayName,
        reference_key: referenceKey,
        consent_statement: values.consentStatement,
        signed_by: values.signedBy,
        signed_at: values.signedAt,
        confirm_consent: true,
      });
      toast.success(`Speaker ${values.speakerId} added with a consent record`);
      form.reset();
      setFile(null);
      upload.reset();
      onCreated?.();
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not add the speaker");
    }
  };

  return (
    <Form {...form}>
      <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
        <div className="grid gap-4 md:grid-cols-2">
          <FormField control={form.control} name="speakerId" render={({ field }) => (
            <FormItem>
              <FormLabel>Speaker id</FormLabel>
              <FormControl><Input placeholder="host-1" className="font-mono" autoComplete="off" {...field} /></FormControl>
              <FormDescription>Lowercase letters, digits and dashes. Cannot be reused.</FormDescription>
              <FormMessage />
            </FormItem>
          )} />
          <FormField control={form.control} name="displayName" render={({ field }) => (
            <FormItem>
              <FormLabel>Display name</FormLabel>
              <FormControl><Input placeholder="Host One" {...field} /></FormControl>
              <FormMessage />
            </FormItem>
          )} />
        </div>
        <div className="space-y-2">
          <Dropzone
            accept={REFERENCE_AUDIO_TYPES}
            maxSize={MAX_REFERENCE_BYTES}
            label="reference sample"
            hint="20 to 60 s of clean speech by this speaker, recorded for this purpose (wav, mp3 or m4a)."
            selected={file}
            disabled={busy}
            onFileSelected={(f) => { setFile(f); setFileError(null); upload.reset(); }}
            onFileRejected={setFileError}
          />
          {fileError && <p className="text-sm text-destructive">{fileError}</p>}
          {file && <UploadProgress filename={file.name} phase={upload.phase} percent={upload.percent} error={upload.error} />}
        </div>
        <FormField control={form.control} name="consentStatement" render={({ field }) => (
          <FormItem>
            <FormLabel>Consent statement</FormLabel>
            <FormControl>
              <Textarea placeholder={SUGGESTED_CONSENT_STATEMENT} className="min-h-24" {...field} />
            </FormControl>
            <FormDescription>The exact text the speaker agreed to. Stored as evidence; never edited.</FormDescription>
            <FormMessage />
          </FormItem>
        )} />
        <div className="grid gap-4 md:grid-cols-2">
          <FormField control={form.control} name="signedBy" render={({ field }) => (
            <FormItem>
              <FormLabel>Signed by</FormLabel>
              <FormControl><Input placeholder="Full name of the signer" {...field} /></FormControl>
              <FormMessage />
            </FormItem>
          )} />
          <FormField control={form.control} name="signedAt" render={({ field }) => (
            <FormItem>
              <FormLabel>Signed at</FormLabel>
              <FormControl><Input type="date" className="w-44" {...field} /></FormControl>
              <FormDescription>Defaults to today.</FormDescription>
              <FormMessage />
            </FormItem>
          )} />
        </div>
        <FormField control={form.control} name="confirmConsent" render={({ field }) => (
          <FormItem className="flex flex-row items-start gap-3 rounded-md border border-border p-3">
            <FormControl>
              <Checkbox checked={field.value} onCheckedChange={(v) => field.onChange(v === true)} />
            </FormControl>
            <div className="grid gap-1 leading-none">
              <FormLabel>I am the speaker, or I hold the speaker&apos;s written consent for voice cloning</FormLabel>
              <FormMessage />
            </div>
          </FormItem>
        )} />
        <div className="flex justify-end">
          <Button type="submit" disabled={busy}>
            {upload.phase === "uploading" ? "Uploading…" : create.isPending ? "Saving…" : "Add speaker"}
          </Button>
        </div>
      </form>
    </Form>
  );
}
