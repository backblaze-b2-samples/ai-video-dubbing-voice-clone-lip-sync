"use client";

import { useCallback, useId } from "react";
import { useDropzone, type FileRejection } from "react-dropzone";
import { Upload, FileIcon } from "lucide-react";

import { humanizeBytes } from "@/lib/utils";

interface DropzoneProps {
  /** react-dropzone `accept`: MIME type -> extensions. */
  accept: Record<string, string[]>;
  maxSize: number;
  onFileSelected: (file: File) => void;
  onFileRejected: (message: string) => void;
  /** Short label of what to drop, e.g. "source video". */
  label: string;
  /** Safe-default guidance shown under the title. */
  hint: string;
  selected?: File | null;
  disabled?: boolean;
}

function rejectionMessage(rejections: FileRejection[], maxSize: number): string {
  const first = rejections[0];
  const code = first?.errors[0]?.code;
  if (code === "file-too-large") return `File is larger than ${humanizeBytes(maxSize)}`;
  if (code === "file-invalid-type") return "That file type is not accepted here";
  if (code === "too-many-files") return "Drop one file";
  return first?.errors[0]?.message ?? "File rejected";
}

/** Single-file drop target for the direct-to-B2 upload flows. */
export function Dropzone({
  accept,
  maxSize,
  onFileSelected,
  onFileRejected,
  label,
  hint,
  selected,
  disabled,
}: DropzoneProps) {
  const descriptionId = useId();
  const onDrop = useCallback(
    (accepted: File[]) => {
      if (accepted[0]) onFileSelected(accepted[0]);
    },
    [onFileSelected],
  );
  const onDropRejected = useCallback(
    (rejections: FileRejection[]) => onFileRejected(rejectionMessage(rejections, maxSize)),
    [onFileRejected, maxSize],
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    onDropRejected,
    accept,
    maxSize,
    disabled,
    multiple: false,
  });

  const active = isDragActive && !disabled;
  const title = selected
    ? selected.name
    : active
      ? `Drop the ${label} here`
      : `Drag the ${label} here, or click to browse`;
  const description = selected
    ? `${humanizeBytes(selected.size)} · click or drop to replace`
    : hint;

  let stateClasses = "border-border hover:border-primary/60 hover:bg-muted/60";
  if (disabled) stateClasses = "border-border cursor-not-allowed opacity-80";
  else if (active) stateClasses = "border-primary bg-[var(--accent-subtle)] dropzone-active";

  return (
    <div
      {...getRootProps({
        "aria-describedby": descriptionId,
        "aria-disabled": disabled,
        "aria-label": `Choose the ${label}`,
        role: "button",
      })}
      className={[
        "flex min-h-32 cursor-pointer flex-col items-center justify-center rounded-md",
        "border-2 border-dashed px-4 py-6 text-center transition-colors",
        stateClasses,
      ].join(" ")}
    >
      <input {...getInputProps({ "aria-label": `Choose the ${label}` })} />
      <div className="flex flex-col items-center gap-2">
        <div className="flex h-10 w-10 items-center justify-center rounded-md border border-border bg-muted">
          {selected ? (
            <FileIcon className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
          ) : (
            <Upload className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
          )}
        </div>
        <p className="text-sm font-semibold [overflow-wrap:anywhere]">{title}</p>
        <p id={descriptionId} className="max-w-md text-xs text-muted-foreground">
          {description}
        </p>
      </div>
    </div>
  );
}
