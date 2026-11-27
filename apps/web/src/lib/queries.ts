"use client";

import {
  useIsMutating,
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from "@tanstack/react-query";
import {
  ApiError,
  createJob,
  createReviewLinks,
  createSpeaker,
  deleteFile,
  deleteJob,
  editTranslation,
  getDownloadUrl,
  getFileDetail,
  getFiles,
  getFileStats,
  getHealth,
  getJob,
  getJobs,
  getModels,
  getPreviewUrl,
  getSpeakers,
  rerenderLanguage,
  revokeSpeaker,
  runJob,
} from "@/lib/api-client";
import { isActive, withQueuedState } from "@/lib/dubbing-options";
import type {
  ConsentRecord,
  CreateJobRequest,
  CreateSpeakerRequest,
  FileMetadata,
  FileMetadataDetail,
  FileUrlResponse,
  JobSummary,
  JobView,
  ReviewLink,
  TranslationEdit,
} from "@ai-video-dubbing-voice-clone-lip-sync/shared";
import { qk } from "@/lib/generated/query-keys";

// Query keys are GENERATED from the API contract (`pnpm gen:api`) and their
// hierarchy is declared in `scripts/gen/api-gen.config.json`, so invalidating
// a parent key still reaches its children and no hook can invent a key the API
// cannot answer. Re-exported here because this module is the data layer's
// public surface: components and tests import `qk` from `@/lib/queries`.
//
// The caching policy below — staleTime, refetchInterval, retry, `enabled`
// gating, the query-vs-mutation choice, and the cache surgery in
// `dropDeletedFileFromCache` — is hand-written on purpose and is never
// generated.
export { qk };

export type Health = Awaited<ReturnType<typeof getHealth>>;

/**
 * Gate a query on something being open/visible. Deliberately the only option we
 * expose, so callers can't drift the caching policy per call site — the ⌘K
 * palette reuses `useFiles`' key (and therefore its cache) instead of fetching
 * its own private, smaller list.
 */
export interface QueryGate {
  enabled?: boolean;
}

export function useFiles(prefix = "", limit = 100, { enabled = true }: QueryGate = {}) {
  return useQuery<FileMetadata[], ApiError>({
    queryKey: qk.files(prefix, limit),
    queryFn: () => getFiles(prefix, limit),
    enabled,
  });
}

export function useFileStats({ enabled = true }: QueryGate = {}) {
  return useQuery({
    queryKey: qk.stats(),
    queryFn: getFileStats,
    enabled,
  });
}

// Presigned preview URL — only fetched when `enabled` is true (e.g., when
// the dialog opens for a specific file). Kept short-lived (60s) because
// the URL itself has a presigned expiry and is cheap to regenerate.
export function usePreviewUrl(key: string | undefined, enabled: boolean) {
  return useQuery({
    queryKey: qk.preview(key ?? ""),
    queryFn: () => getPreviewUrl(key as string),
    enabled: enabled && !!key,
    staleTime: 60_000,
  });
}

// Rich metadata for an already-stored file. The server recomputes it on demand
// (a full object download), so it's only fetched when `enabled` — i.e. the
// preview dialog is open AND the user expands "Detailed metadata". Kept
// short-lived like the preview URL; cheap correctness under key overwrites.
export function useFileDetail(key: string | undefined, enabled: boolean) {
  return useQuery<FileMetadataDetail, ApiError>({
    queryKey: qk.detail(key ?? ""),
    queryFn: () => getFileDetail(key as string),
    enabled: enabled && !!key,
    staleTime: 60_000,
  });
}

// Health poll for the top-of-app B2 banner. `retry: false` and letting a
// failed fetch leave `data` undefined keeps a down API silent (the
// per-component ErrorState covers that); the banner only reacts to an up API
// reporting b2_connected: false. Polls every 60s and on window focus.
export function useHealth() {
  return useQuery<Health>({
    queryKey: qk.health(),
    queryFn: getHealth,
    refetchInterval: 60_000,
    staleTime: 30_000,
    retry: false,
  });
}

/**
 * Drop a deleted object from every cached file list, plus its own cached
 * preview/detail entries.
 *
 * Invalidation alone is not enough: the refetch re-lists the whole bucket and
 * took 5-6s in practice, so the success toast fired while the row was still
 * listed — and using that stale row's Preview 404'd. Editing the cache makes
 * the row disappear with the toast; the invalidation that follows still
 * reconciles against the server.
 *
 * Exported for tests — the mutation below is its only production caller.
 */
export function dropDeletedFileFromCache(qc: QueryClient, fileKey: string) {
  qc.setQueriesData<FileMetadata[]>(
    // Partial key: matches qk.files(prefix, limit) for every prefix/limit.
    { queryKey: [...qk.all, "files"] },
    (previous) =>
      previous ? previous.filter((file) => file.key !== fileKey) : previous,
  );
  // A presigned URL for a deleted key can only 404 now.
  qc.removeQueries({ queryKey: qk.preview(fileKey) });
  qc.removeQueries({ queryKey: qk.detail(fileKey) });
}

/**
 * Fetch a download URL for one file.
 *
 * A mutation, not a query: it has a server side effect (it bumps the download
 * counter) and it must never be cached or replayed. Being a mutation is also
 * what gives the UI an honest pending state — the old code awaited the presign
 * inside a plain click handler, so a slow round trip left the screen completely
 * unchanged and a user could not tell a working download from a dead button.
 *
 * The caller performs the navigation (see `lib/browser-download.ts`) and gets
 * `isPending` / `variables` for the pending row.
 */
export function useDownloadUrl() {
  const qc = useQueryClient();
  return useMutation<FileUrlResponse, ApiError, FileMetadata>({
    mutationFn: (file) => getDownloadUrl(file.key),
    // The server counted a download, so the cached stats are now stale.
    // Cheap: /files/stats reads a cached bucket listing.
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.stats() }),
  });
}

export function useDeleteFile() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (fileKey: string) => deleteFile(fileKey),
    onSuccess: (_data, fileKey) => {
      // Remove the row immediately, then reconcile everything (lists, stats,
      // activity) against the server in the background.
      dropDeletedFileFromCache(qc, fileKey);
      qc.invalidateQueries({ queryKey: qk.all });
    },
  });
}

// --- Dubbing ---------------------------------------------------------------

const JOBS_ROOT = [...qk.all, "jobs"] as const;
const SPEAKERS_ROOT = [...qk.all, "speakers"] as const;
const FILES_ROOT = [...qk.all, "files"] as const;

/** Path parameters are not part of the generated keys; append the id here. */
export const jobKey = (videoId: string) => [...qk.job(), videoId] as const;

// Pinned model list, device and lip-sync availability. Changes only when the
// API restarts, so it is cached for a minute.
export function useModels() {
  return useQuery({ queryKey: qk.models(), queryFn: getModels, staleTime: 60_000 });
}

export function useSpeakers() {
  return useQuery({ queryKey: qk.speakers(), queryFn: getSpeakers });
}

export function useCreateSpeaker() {
  const qc = useQueryClient();
  return useMutation<ConsentRecord, ApiError, CreateSpeakerRequest>({
    mutationFn: createSpeaker,
    onSuccess: () => qc.invalidateQueries({ queryKey: SPEAKERS_ROOT }),
  });
}

export function useRevokeSpeaker() {
  const qc = useQueryClient();
  return useMutation<ConsentRecord, ApiError, string>({
    mutationFn: revokeSpeaker,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: SPEAKERS_ROOT });
      qc.invalidateQueries({ queryKey: FILES_ROOT });
    },
  });
}

// The library polls every 5 s while any job is queued or running, and stops
// once everything has settled.
export function useJobs(status?: string) {
  return useQuery<JobSummary[], ApiError>({
    queryKey: qk.jobs(status),
    queryFn: () => getJobs(status),
    refetchInterval: (query) =>
      query.state.data?.some((j) => isActive(j.status)) ? 5_000 : false,
  });
}

// Marks the Run / Resume and Re-render mutations, so the job poll can pause
// while one is in flight instead of overwriting its optimistic "queued" state.
const QUEUE_MUTATION_KEY = [...JOBS_ROOT, "queue"] as const;

// Job detail polls every 2 s while the worker has it, for the stage timeline.
export function useJob(videoId: string | null) {
  const queueing = useIsMutating({ mutationKey: QUEUE_MUTATION_KEY }) > 0;
  return useQuery<JobView, ApiError>({
    queryKey: jobKey(videoId ?? ""),
    queryFn: () => getJob(videoId as string),
    enabled: !!videoId,
    refetchInterval: (query) => {
      const view = query.state.data;
      if (queueing) return false;
      return view && isActive(view.manifest.status, view.live.state) ? 2_000 : false;
    },
  });
}

function useJobMutation<TVars, TResult = JobView>(
  fn: (vars: TVars) => Promise<TResult>,
) {
  const qc = useQueryClient();
  return useMutation<TResult, ApiError, TVars>({
    mutationFn: fn,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: JOBS_ROOT });
      qc.invalidateQueries({ queryKey: FILES_ROOT });
    },
  });
}

export function useCreateJob() {
  return useJobMutation((body: CreateJobRequest) => createJob(body));
}

// Run / Resume and Re-render flip the cached job to "queued" on click, then
// replace it with the API's answer (which is already queued), so the page never
// shows the old settled state while the request is in flight.
function useQueueJobMutation<TVars>(
  videoIdOf: (vars: TVars) => string,
  fn: (vars: TVars) => Promise<JobView>,
) {
  const qc = useQueryClient();
  return useMutation<JobView, ApiError, TVars, { previous?: JobView }>({
    mutationKey: QUEUE_MUTATION_KEY,
    mutationFn: fn,
    onMutate: async (vars) => {
      const key = jobKey(videoIdOf(vars));
      await qc.cancelQueries({ queryKey: key });
      const previous = qc.getQueryData<JobView>(key);
      if (previous) qc.setQueryData<JobView>(key, withQueuedState(previous));
      return { previous };
    },
    onError: (_e, vars, context) => {
      if (context?.previous) qc.setQueryData(jobKey(videoIdOf(vars)), context.previous);
    },
    onSuccess: (view, vars) => {
      qc.setQueryData(jobKey(videoIdOf(vars)), view);
      qc.invalidateQueries({ queryKey: JOBS_ROOT });
      qc.invalidateQueries({ queryKey: FILES_ROOT });
    },
  });
}

export function useRunJob() {
  return useQueueJobMutation((videoId: string) => videoId, (videoId) => runJob(videoId));
}

export function useEditTranslation() {
  return useJobMutation(
    (v: { videoId: string; lang: string; edit: TranslationEdit }) =>
      editTranslation(v.videoId, v.lang, v.edit),
  );
}

export function useRerender() {
  return useQueueJobMutation(
    (v: { videoId: string; lang: string }) => v.videoId,
    (v) => rerenderLanguage(v.videoId, v.lang),
  );
}

export function useDeleteJob() {
  return useJobMutation((videoId: string) => deleteJob(videoId));
}

// A mutation, not a query: each call mints new presigned URLs with their own
// expiry, which must never be served from a cache.
export function useReviewLinks() {
  return useMutation<ReviewLink[], ApiError, { videoId: string; ttl: number }>({
    mutationFn: ({ videoId, ttl }) => createReviewLinks(videoId, ttl),
  });
}
