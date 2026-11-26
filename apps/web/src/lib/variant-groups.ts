import type { FileMetadata } from "@ai-video-dubbing-voice-clone-lip-sync/shared";

const VARIANT_KEY = /^dubbing\/variants\/([a-z0-9][a-z0-9-]{0,62})\/([a-z]{2})\.mp4$/;

export interface VariantGroup {
  videoId: string;
  files: { lang: string; file: FileMetadata }[];
}

/**
 * Group `dubbing/variants/<video-id>/<lang>.mp4` objects by video, newest
 * video first, languages alphabetical. Keys of any other shape are ignored.
 */
export function groupVariants(files: FileMetadata[]): VariantGroup[] {
  const groups = new Map<string, { latest: string; files: VariantGroup["files"] }>();
  for (const file of files) {
    const match = VARIANT_KEY.exec(file.key);
    if (!match) continue;
    const [, videoId, lang] = match;
    const group = groups.get(videoId) ?? { latest: "", files: [] };
    group.files.push({ lang, file });
    if (file.uploaded_at > group.latest) group.latest = file.uploaded_at;
    groups.set(videoId, group);
  }
  return [...groups.entries()]
    .sort((a, b) => b[1].latest.localeCompare(a[1].latest))
    .map(([videoId, g]) => ({
      videoId,
      files: g.files.sort((a, b) => a.lang.localeCompare(b.lang)),
    }));
}
