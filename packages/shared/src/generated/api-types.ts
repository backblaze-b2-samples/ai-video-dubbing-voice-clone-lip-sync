// GENERATED FILE — DO NOT EDIT.
//
// Written by `pnpm gen:api` from:
//   docs/api/openapi.json
//
// Hand edits are discarded by the next `pnpm gen:api`. `pnpm gen:check`
// (part of `pnpm verify:web`) fails while this file disagrees with the
// contract. To change what is here, change the FastAPI route or Pydantic
// model and re-run `pnpm contract:export && pnpm gen:api`.

/**
 * `dubbing/consent/<speaker-id>/consent.json`. Evidence: never rewritten,
 * only revoked.
 */
export interface ConsentRecord {
  consent_statement: string;
  created_at: string;
  display_name: string;
  reference_key: string;
  reference_sha256: string;
  revoked_at: string | null;
  scope: string;
  signed_at: string;
  signed_by: string;
  speaker_id: string;
}

/** The consent record a job's voice was cloned under, frozen at job time. */
export interface ConsentRef {
  key: string;
  reference_key: string;
  reference_sha256: string;
  sha256: string;
  signed_at: string;
}

export interface CreateJobRequest {
  lip_sync?: boolean;
  /**
   * New clients should send their chosen model. Omitting this field
   * preserves the MuseTalk behavior of legacy clients.
   */
  lip_sync_model?: string;
  source_key: string;
  source_lang?: string | null;
  speaker_id: string;
  target_languages: string[];
  translator?: string | null;
  video_id: string;
}

export interface CreateSpeakerRequest {
  /** The 'I am the speaker, or I hold the speaker's written consent' box. */
  confirm_consent: boolean;
  consent_statement: string;
  display_name: string;
  reference_key: string;
  signed_at: string;
  signed_by: string;
  speaker_id: string;
}

/** One day's upload count, for the dashboard activity chart. */
export interface DailyUploadCount {
  date: string;
  uploads: number;
}

/** Acknowledgement that one object was removed from the bucket. */
export interface DeleteFileResponse {
  deleted: boolean;
  key: string;
}

export interface DeleteJobResponse {
  deleted_keys: string[];
  video_id: string;
}

/** Per-video record of every stage output, checksum, model and consent. */
export interface DubbingManifest {
  ai_dubbed: boolean;
  consent: ConsentRef;
  created_at: string;
  lip_sync: boolean;
  lip_sync_model: string;
  schema_version: number;
  source: SourceInfo;
  source_lang: string | null;
  speaker_id: string;
  stages: StageRecord[];
  status: string;
  target_languages: string[];
  translator: string;
  updated_at: string;
  variants: VariantRecord[];
  video_id: string;
  warnings: string[];
}

/** One stored object as the file list and the by-key metadata route see it. */
export interface FileMetadata {
  content_type: string;
  filename: string;
  folder: string;
  key: string;
  size_bytes: number;
  size_human: string;
  uploaded_at: string;
  /**
   * Public object URL, set only when B2_PUBLIC_URL_BASE is configured and
   * the bucket is public. Null otherwise — the UI asks for a presigned URL
   * instead.
   */
  url: string | null;
}

/** Rich metadata recomputed on demand by re-reading the stored object. */
export interface FileMetadataDetail {
  /** Audio/video: bits per second. */
  bitrate: number | null;
  /** Audio/video: codec name. */
  codec: string | null;
  /** Audio/video: duration in seconds. */
  duration_seconds: number | null;
  /**
   * Image-specific: EXIF tags, values stringified. Null for non-images or
   * when no EXIF block was present.
   */
  exif: Record<string, string> | null;
  extension: string;
  filename: string;
  /** Image-specific: pixel height. Null for non-images. */
  image_height: number | null;
  /** Image-specific: pixel width. Null for non-images. */
  image_width: number | null;
  md5: string;
  /**
   * Set when a format-specific extractor was skipped or failed (e.g. an
   * image above Pillow's decompression-bomb limit). The core fields are
   * always exact, so the UI shows this instead of silently dropping the
   * Image / PDF section.
   */
  metadata_warning: string | null;
  mime_type: string;
  /** PDF-specific: author. */
  pdf_author: string | null;
  /** PDF-specific: page count. Null for non-PDFs. */
  pdf_pages: number | null;
  /** PDF-specific: title. */
  pdf_title: string | null;
  sha256: string;
  size_bytes: number;
  size_human: string;
  uploaded_at: string;
}

/** A short-lived presigned GET for downloading or previewing one object. */
export interface FileUrlResponse {
  /**
   * Presigned GET URL. Download URLs force an attachment disposition;
   * preview URLs are signed inline so a PDF renders in place.
   */
  url: string;
}

export interface HTTPValidationError {
  detail?: ValidationError[];
}

/**
 * Liveness plus B2 reachability. The route answers HTTP 200 even when B2
 * is unreachable, so a caller must read `b2_connected` rather than
 * trusting the status code.
 */
export interface HealthStatus {
  /** True when the bucket answered a cheap head request. */
  b2_connected: boolean;
  /** "healthy" when B2 answered, else "degraded". */
  status: string;
}

export interface JobSummary {
  languages: string[];
  speaker_id: string;
  stages_done: number;
  stages_total: number;
  status: string;
  updated_at: string;
  video_id: string;
}

export interface JobView {
  live: LiveStatus;
  manifest: DubbingManifest;
  speech_text: SpeechText | null;
  translations: Record<string, TranslationDoc>;
}

export interface LipSyncModelInfo {
  available: boolean;
  id: string;
  reason: string | null;
}

/** In-process view of the worker, never persisted. */
export interface LiveStatus {
  current_language: string | null;
  current_stage: string | null;
  error: string | null;
  /**
   * 0..1 share of the job's stages finished, including the running stage's
   * own share.
   */
  progress: number;
  /** What the running stage is on, e.g. `frame 120/250`. */
  stage_detail: string | null;
  /**
   * 0..1 share of the running stage done, for stages that report it (voice
   * per segment, lip sync per frame).
   */
  stage_progress: number | null;
  state: string;
}

export interface ModelCatalog {
  default_lip_sync_model: string;
  device: string;
  languages: string[];
  lip_sync_models: LipSyncModelInfo[];
  lipsync_available: boolean;
  review_link_ttl_seconds: number;
  stages: ModelInfo[];
  translator: string;
}

export interface ModelInfo {
  id: string;
  language: string | null;
  license: string;
  loaded: boolean;
  revision: string;
  role: string;
  source: string;
  stage: string;
}

/**
 * A short-lived presigned PUT the browser uploads to, plus the exact
 * headers it must send. `Content-Length` and `content-type` are signed
 * into the URL, so B2 rejects a body of any other size or type.
 */
export interface PresignUploadResponse {
  content_type: string;
  expires_in: number;
  /**
   * Signed into the URL, so the browser must send them verbatim — B2
   * answers a mismatch with 403.
   */
  headers: Record<string, string>;
  key: string;
  method: string;
  url: string;
}

export interface ReferenceUploadRequest {
  content_type: string;
  filename: string;
  size_bytes: number;
  speaker_id: string;
}

export interface ReviewLink {
  ai_label: string;
  expires_at: string;
  key: string;
  language: string;
  lip_synced: boolean;
  url: string;
}

export interface ReviewLinkRequest {
  expires_in_seconds?: number;
}

export interface SegmentEdit {
  index: number;
  text: string;
}

export interface SourceInfo {
  duration_s: number;
  fps: number;
  key: string;
  sha256: string;
  size_bytes: number;
}

export interface SourceUploadRequest {
  content_type: string;
  filename: string;
  size_bytes: number;
  video_id: string;
}

export interface SpeakerSummary {
  display_name: string;
  reference_key: string;
  revoked: boolean;
  signed_at: string;
  speaker_id: string;
}

/** `speech-text.json`: the timed transcript of the source audio. */
export interface SpeechText {
  language: string;
  model: string;
  segments: TimedSegment[];
}

export interface StageRecord {
  error: string | null;
  finished_at: string | null;
  /** Null for shared stages. */
  language: string | null;
  model: string | null;
  model_license: string | null;
  model_revision: string | null;
  output_key: string | null;
  seconds: number | null;
  sha256: string | null;
  size_bytes: number | null;
  stage: string;
  started_at: string | null;
  status: string;
}

export interface TimedSegment {
  end: number;
  index: number;
  start: number;
  text: string;
}

/** `<lang>/translation.json`: timed segments in the target language. */
export interface TranslationDoc {
  edited: boolean;
  language: string;
  model: string;
  segments: TimedSegment[];
  source_language: string;
}

export interface TranslationEdit {
  segments: SegmentEdit[];
}

/** Aggregate bucket figures behind the dashboard stat cards. */
export interface UploadStats {
  total_downloads: number;
  total_files: number;
  total_size_bytes: number;
  total_size_human: string;
  uploads_today: number;
}

export interface ValidationError {
  ctx?: Record<string, unknown>;
  input?: unknown;
  loc: (string | number)[];
  msg: string;
  type: string;
}

export interface VariantRecord {
  ai_dubbed: boolean;
  ai_label: string;
  key: string;
  language: string;
  lip_synced: boolean;
  sha256: string;
  size_bytes: number;
}
