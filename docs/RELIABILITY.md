<!-- last_verified: 2026-11-26 -->
# Reliability

Reliability expectations and practices for this project.

## Health Checks

- `GET /health` verifies B2 connectivity and returns `healthy` or `degraded`
- Health endpoint is always available, even when B2 is down
- The B2 client bounds connection attempts to 5 seconds, socket reads to 30
  seconds, and standard retries to 3 total attempts. Normal tests mock this
  boundary and deny network access; real connectivity is opt-in through
  `RUN_LIVE_B2_TESTS=1 pnpm test:live:b2`.

## Error Handling

- HTTP handlers return structured error responses with appropriate status codes
- External service failures (B2) are caught and surfaced as 500/503 responses
- No unhandled exceptions leak stack traces to clients
- Uncaught exceptions are converted to a typed JSON 500 (`{"detail": "Internal server error"}`, modeled by `app.types.ErrorResponse`) by the catch-all in `timing_middleware`
- **Error responses carry CORS headers.** `CORSMiddleware` is registered LAST in `main.py` so it is the outermost middleware and wraps every response — including uncaught-exception 500s produced by the inner catch-all. This is intentional and load-bearing: if a 500 shipped without `Access-Control-Allow-Origin`, the browser would block it and the frontend would surface only an opaque "network error", hiding the real server bug. Regression-guarded by `tests/test_error_handling.py::test_unhandled_exception_500_carries_cors_headers`.

## Logging

- Structured JSON logging via Python stdlib
- Every request gets a `request_id` for tracing
- Log levels: ERROR for failures, WARNING for degraded state, INFO for requests

## Observability

- Request timing middleware logs duration for every request
- `/metrics` endpoint exposes basic Prometheus-format counters

## Stateful Counters — durability caveats

The download counter and the `/metrics` counters are **in-process, per replica**. Consequences to plan for before scaling:

- **Download counter** (`app/repo/counter.py`) persists to a JSON file at `DOWNLOAD_COUNT_FILE` (default `.data/download_count.json`, resolved from the repo root — deliberately outside `services/api/`, which `uvicorn --reload` watches, so a download never writes into the dev reloader's watch tree). On an ephemeral filesystem it **resets to 0 on every redeploy**. With multiple replicas or Function instances each keeps its own file/count. For durable, shared counts: mount a persistent volume or swap the adapter for Redis/DB.
- **`/metrics` counters** live in process memory and reset on restart. Behind a load balancer, each replica reports only its own slice — scrape with an instance label and aggregate, or push to a shared collector.

## Rate Limiting

- Per-IP fixed-window limiter (`app/runtime/ratelimit.py`); `RATE_LIMIT_PER_MINUTE` / `RATE_LIMIT_WRITE_PER_MINUTE` are the budgets. Rejected requests get `429` with a `Retry-After` header.
- Counters are in-process per replica; horizontal scaling needs a shared store (e.g. Redis) for a global limit.

## Graceful Degradation

- File listing returns empty list (not error) when B2 has no objects
- Metadata extraction failures return partial metadata with a `metadata_warning`
- Frontend shows skeleton states while loading, error states on failure — and, for the bucket-listing waits that can run for seconds, on-screen copy that escalates instead of silent skeletons (`lib/loading-progress.ts`)
- A full bucket listing (needed by both `/files` and `/files/stats`) is cached, warmed at startup, and served **stale-while-revalidate**: after the first scan, an expired entry is returned immediately while a background thread refreshes it, so a slow or failing B2 list never turns into a user-visible 8-20s wait. `LIST_CACHE_TTL_SECONDS` (default 300) bounds staleness for changes made outside this app; the app's own writes and deletes invalidate the cache outright. A failed background refresh keeps serving the previous snapshot and is logged
- `WARM_LIST_CACHE_ON_STARTUP=false` skips the startup scan (offline dev, or when startup must not touch B2)

## Dubbing Jobs

### Single writer

`dubbing/manifests/<video-id>.json` is read-modify-written under a per-video
`threading.RLock` in `repo/manifest_store.py`. That is safe because the single
API process is the single writer: the request handlers and the one job worker
thread share the same `ManifestStore`. Running two API processes against one
bucket is not supported; it would need a conditional write (ETag `If-Match`) or
a lock outside the process. Edits and re-renders are refused with
`409 job_running` while the job is queued or running, so a request never
overwrites a manifest the worker is updating.

### Stage resume

- The manifest is written after every stage (and when a stage starts), so a
  killed process loses at most the stage that was running.
- A stage is skipped only when its record is `done` **and** `head_object` on its
  `output_key` returns the recorded `sha256` metadata. An output deleted or
  replaced in B2 is therefore re-run, never trusted.
- Every stage reads its inputs from B2 (cached in a per-job scratch directory
  under `DUBBING_WORK_DIR`, wiped at the end), so a resume on another machine
  works from the bucket alone.
- The queue and live status are in memory: after a restart, queued jobs are not
  re-run automatically; `POST /jobs/{id}/run` (or `scripts/dub.py resume`)
  resumes them. `DUBBING_STOP_AFTER=<stage>` stops a run on purpose (test hook
  for the live resume test).

### Re-render isolation

- Editing one language's translation marks only that language's `voice` and
  `lipsync` records `stale`. Resume and re-render keep the lip-sync model
  recorded in the manifest. A TBDub runtime or inference failure is recorded
  on that language's stage. The worker terminates the child process group if
  inference exceeds its 30-minute deadline.
- Re-rendering deletes that language's stale variant, then runs the pipeline for
  that language only; shared stages and the edited translation are skipped by
  the resume rule, and no other language's record or object is touched (asserted
  in `tests/test_translation_edit.py`).
- A per-language failure does not stop the other languages: the job ends
  `partial` when some variants exist, `failed` when none do.

### GPU memory

Stages run stage-major and release each model family (`del`, `gc.collect()`,
`torch.cuda.empty_cache()`) before the next, so peak memory is the largest
single stage. `scripts/gpu_preflight.py` measures it per stage and fails above
24 GiB. Only one job runs at a time.

### Missing model stack

Without `requirements-model.txt` installed, the first model stage fails with an
actionable message (`repo/model_cache.py::ModelStackMissing`) recorded on the
stage; the API, the UI and the job record stay healthy.

## Deployment

- `/health` confirms process readiness and still answers 200 when B2 is
  degraded; check `b2_connected: true` as well.
- The API runs on one GPU host as one process (see Single writer above). Follow
  [infra/gpu-vm/README.md](../infra/gpu-vm/README.md) for setup, preflight,
  the live test and cleanup.
- Environment-specific configuration uses environment variables; no
  environment values are committed to the repository.
