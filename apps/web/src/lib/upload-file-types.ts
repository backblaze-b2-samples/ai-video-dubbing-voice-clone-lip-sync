/**
 * Client-side allow-lists for the two dropzones, mirroring the backend's
 * `SOURCE_TYPES` and `REFERENCE_TYPES` in `services/api/app/repo/dubbing_keys.py`.
 * The server re-validates every upload; these only give instant feedback and
 * filter the OS file picker.
 *
 * Shape matches react-dropzone's `accept`: MIME type → matching extensions.
 */
export const SOURCE_VIDEO_TYPES: Record<string, string[]> = {
  "video/mp4": [".mp4"],
  "video/quicktime": [".mov"],
  "video/webm": [".webm"],
};

export const REFERENCE_AUDIO_TYPES: Record<string, string[]> = {
  "audio/wav": [".wav"],
  "audio/x-wav": [".wav"],
  "audio/mpeg": [".mp3"],
  "audio/mp4": [".m4a"],
  "audio/x-m4a": [".m4a"],
};

export const MAX_SOURCE_BYTES = 1024 * 1024 * 1024; // 1 GiB, API: max_source_bytes
export const MAX_REFERENCE_BYTES = 50 * 1024 * 1024; // 50 MiB, API: max_reference_bytes
