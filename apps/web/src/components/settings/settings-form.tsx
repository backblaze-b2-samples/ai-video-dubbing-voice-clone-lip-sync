"use client";

import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useTheme } from "next-themes";
import { toast } from "sonner";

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
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { LipSyncModelOptions } from "@/components/jobs/lip-sync-model-options";
import { TranslatorOptions } from "@/components/jobs/translator-options";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  TARGET_LANGUAGES,
  TRANSLATION_MODEL_DESCRIPTION,
  TRANSLATION_MODEL_LABEL,
  TTL_OPTIONS,
  languageLabel,
} from "@/lib/dubbing-options";
import {
  DUBBING_PREFERENCES_DEFAULTS,
  initialTranslator,
  loadDubbingPreferences,
  saveDubbingPreferences,
  serverDefaultTranslator,
} from "@/lib/dubbing-preferences";
import { useModels } from "@/lib/queries";
import { settingsSchema, type SettingsValues } from "@/lib/settings-schema";
import { DEFAULT_THEME, THEME_OPTIONS, normalizeTheme } from "@/lib/theme-preference";

function toForm(theme: SettingsValues["theme"], serverTranslator?: string): SettingsValues {
  const prefs = loadDubbingPreferences();
  return {
    theme,
    defaultLanguages: prefs.defaultLanguages,
    // Nothing saved yet: the API's configured TRANSLATOR, same as the New job form.
    translator: initialTranslator(serverTranslator),
    lipSyncModel: prefs.lipSyncModel,
    reviewLinkTtl: String(prefs.reviewLinkTtl),
  };
}

const defaultValues: SettingsValues = {
  theme: DEFAULT_THEME,
  defaultLanguages: DUBBING_PREFERENCES_DEFAULTS.defaultLanguages,
  translator: DUBBING_PREFERENCES_DEFAULTS.translator,
  lipSyncModel: DUBBING_PREFERENCES_DEFAULTS.lipSyncModel,
  reviewLinkTtl: String(DUBBING_PREFERENCES_DEFAULTS.reviewLinkTtl),
};

/**
 * Theme is owned by next-themes; the dubbing defaults (target languages,
 * translation model, lip-sync model, review-link lifetime) are saved in this browser and pre-fill
 * the New job form and the Review links dialog. Opens pre-filled.
 */
export function SettingsForm() {
  const [submitting, setSubmitting] = useState(false);
  const { setTheme, theme } = useTheme();
  const hydratedRef = useRef(false);
  const form = useForm<SettingsValues>({ resolver: zodResolver(settingsSchema), defaultValues });
  const { data: models } = useModels();
  const serverDefault = serverDefaultTranslator(models?.translator);

  useEffect(() => {
    if (hydratedRef.current || theme === undefined) return;
    hydratedRef.current = true;
    form.reset(toForm(normalizeTheme(theme), models?.translator));
  }, [form, theme, models?.translator]);
  // /models can answer after the form hydrated: follow it unless the user picked one.
  useEffect(() => {
    if (models && !form.getFieldState("translator").isDirty) {
      form.setValue("translator", initialTranslator(models.translator));
    }
  }, [form, models]);

  const onSubmit = (values: SettingsValues) => {
    setSubmitting(true);
    setTheme(values.theme);
    const stored = saveDubbingPreferences({
      defaultLanguages: values.defaultLanguages,
      translator: values.translator,
      lipSyncModel: values.lipSyncModel,
      reviewLinkTtl: Number(values.reviewLinkTtl),
    });
    setSubmitting(false);
    if (stored) {
      toast.success("Preferences saved in this browser");
    } else {
      toast.warning("Theme applied; dubbing defaults not stored", {
        description: "Your browser blocked local storage, so the defaults won't persist.",
      });
    }
  };

  return (
    <Form {...form}>
      <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-6">
        <Card>
          <CardHeader className="border-b border-border px-5 py-4">
            <CardTitle className="card-title">Dubbing defaults</CardTitle>
          </CardHeader>
          <CardContent className="space-y-6 p-5">
            <FormField control={form.control} name="defaultLanguages" render={({ field }) => (
              <FormItem>
                <FormLabel>Default target languages</FormLabel>
                <div className="flex flex-wrap gap-4">
                  {TARGET_LANGUAGES.map((lang) => (
                    <label key={lang} className="flex cursor-pointer items-center gap-2 text-sm">
                      <Checkbox
                        checked={field.value.includes(lang)}
                        onCheckedChange={(checked) =>
                          field.onChange(
                            checked ? [...field.value, lang] : field.value.filter((v) => v !== lang),
                          )
                        }
                      />
                      {languageLabel(lang)}
                    </label>
                  ))}
                </div>
                <FormDescription>Pre-selected on the New job form.</FormDescription>
                <FormMessage />
              </FormItem>
            )} />

            <FormField control={form.control} name="translator" render={({ field }) => (
              <FormItem>
                <FormLabel>Default {TRANSLATION_MODEL_LABEL.toLowerCase()}</FormLabel>
                <FormControl>
                  <TranslatorOptions value={field.value} onChange={field.onChange} defaultId={serverDefault} />
                </FormControl>
                <FormDescription>
                  {TRANSLATION_MODEL_DESCRIPTION} Default is the API&apos;s configured model (<code>TRANSLATOR</code>).
                </FormDescription>
                <FormMessage />
              </FormItem>
            )} />

            <FormField control={form.control} name="lipSyncModel" render={({ field }) => (
              <FormItem>
                <FormLabel>Default lip-sync model</FormLabel>
                <FormControl>
                  <LipSyncModelOptions value={field.value} onValueChange={field.onChange} />
                </FormControl>
                <FormDescription>New jobs use an available model if this choice is unavailable.</FormDescription>
                <FormMessage />
              </FormItem>
            )} />

            <FormField control={form.control} name="reviewLinkTtl" render={({ field }) => (
              <FormItem>
                <FormLabel>Default review link lifetime</FormLabel>
                <Select onValueChange={field.onChange} value={field.value}>
                  <FormControl>
                    <SelectTrigger className="w-44"><SelectValue /></SelectTrigger>
                  </FormControl>
                  <SelectContent>
                    {TTL_OPTIONS.map((o) => (
                      <SelectItem key={o.seconds} value={String(o.seconds)}>{o.label}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <FormDescription>Presigned links cannot outlive 7 days.</FormDescription>
                <FormMessage />
              </FormItem>
            )} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="border-b border-border px-5 py-4">
            <CardTitle className="card-title">Appearance</CardTitle>
          </CardHeader>
          <CardContent className="p-5">
            <FormField control={form.control} name="theme" render={({ field }) => (
              <FormItem>
                <FormLabel>Theme</FormLabel>
                <FormControl>
                  <RadioGroup onValueChange={field.onChange} value={field.value} className="flex gap-6">
                    {THEME_OPTIONS.map((t) => (
                      <label key={t} className="flex cursor-pointer items-center gap-2 text-sm capitalize">
                        <RadioGroupItem value={t} />
                        {t}
                      </label>
                    ))}
                  </RadioGroup>
                </FormControl>
                <FormDescription>The header toggle changes it too.</FormDescription>
                <FormMessage />
              </FormItem>
            )} />
          </CardContent>
        </Card>

        <div className="flex items-center justify-end gap-2">
          <Button type="button" variant="outline" onClick={() => form.reset({ ...defaultValues, translator: serverDefault })}>
            Reset
          </Button>
          <Button type="submit" disabled={submitting}>
            {submitting ? "Saving..." : "Save changes"}
          </Button>
        </div>
      </form>
    </Form>
  );
}
