"use client";

import type { ComponentProps } from "react";

import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { LIP_SYNC_OPTIONS, type LipSyncModelId } from "@/lib/dubbing-options";

type ModelOption = {
  value: LipSyncModelId;
  label: string;
  hint: string;
  disabled?: boolean;
};

export function LipSyncModelOptions({
  options = LIP_SYNC_OPTIONS,
  ...props
}: ComponentProps<typeof RadioGroup> & { options?: readonly ModelOption[] }) {
  return (
    <RadioGroup {...props} className="space-y-1">
      {options.map((option) => (
        <label key={option.value} className="flex flex-wrap items-center gap-2 text-sm">
          <RadioGroupItem value={option.value} disabled={option.disabled} />
          {option.label}
          <span className="text-xs text-muted-foreground">{option.hint}</span>
        </label>
      ))}
    </RadioGroup>
  );
}
