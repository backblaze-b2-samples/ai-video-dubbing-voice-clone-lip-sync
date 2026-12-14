"use client";

import { Badge } from "@/components/ui/badge";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { TRANSLATOR_OPTIONS, type TranslatorId } from "@/lib/dubbing-options";

/**
 * The translation model radio list (text translation, not voice) shared by the
 * New job form and Settings. The "Default" tag marks `defaultId`, the API's
 * configured `TRANSLATOR`, so both surfaces name the same default.
 */
export function TranslatorOptions({
  value,
  onChange,
  defaultId,
}: {
  value: string;
  onChange: (value: string) => void;
  defaultId: TranslatorId;
}) {
  return (
    <RadioGroup value={value} onValueChange={onChange} className="space-y-1">
      {TRANSLATOR_OPTIONS.map((t) => (
        <label key={t.value} className="flex cursor-pointer items-center gap-2 text-sm">
          <RadioGroupItem value={t.value} />
          {t.label}
          {t.value === defaultId && <Badge variant="outline">Default</Badge>}
          <span className="text-xs text-muted-foreground">{t.hint}</span>
        </label>
      ))}
    </RadioGroup>
  );
}
