<!-- last_verified: 2026-11-26 -->
# Feature: Variants and Review Links

## Purpose
Browse every AI-dubbed language variant and share it with reviewers through
presigned links, without making the bucket public.

## Used By
- UI: `/variants` (asset explorer scoped to `dubbing/variants/`), the Review links dialog on `/job` and on each variant group
- API: `GET /files?prefix=dubbing/variants/` (listing), `GET /files-by-key/preview` (inline player URL), `GET /jobs/{video_id}` (lip-sync flag), `POST /jobs/{video_id}/review-links`

## Core Functions
- `services/api/app/service/review.py` — `clamp_ttl()` (60 s to 7 days), `review_links()`
- `apps/web/src/components/variants/variants-explorer.tsx`, `apps/web/src/lib/variant-groups.ts` (`groupVariants()`)
- `apps/web/src/components/jobs/variant-player.tsx` — the presigned URL is minted only when Play is pressed
- `apps/web/src/components/jobs/review-links-dialog.tsx` — TTL segmented control (15 min / 1 h / 24 h / 7 days; default from Settings, 1 h)

## Inputs
- `ReviewLinkRequest.expires_in_seconds`

## Outputs
- `ReviewLink[]`: `language`, `url` (presigned GET, `Content-Disposition: inline`), `expires_at`, `key`, `ai_label`, `lip_synced`

## Flow
- The explorer lists `dubbing/variants/`, groups by video id, shows size, the AI-dubbed badge and whether it is lip-synced or an audio-only dub
- Review links are created per job, one per existing variant

## Edge Cases
- TTL below 60 s or above 604800 s → clamped
- Job without variants → `404 no_variants`
- Variant deleted behind the app → omitted from the links

## UX States (if applicable)
- Empty: "No variants yet"
- Loading: skeleton
- Error: `ErrorState` with retry

## Verification
- Test files: `services/api/tests/test_dubbing_routes.py` (`test_list_view_links_and_delete`), `test_dubbing_media.py` (`test_ttl_is_clamped`), `apps/web/src/lib/variant-groups.test.ts`
- Focused verify command: `cd services/api && .venv/bin/python -m pytest tests/test_dubbing_media.py -q`
- Default pre-PR verify command: `pnpm verify`
- Pass criteria: every link carries the AI-dubbed label; live test fetches each link as `video/mp4`

## Related Docs
- [docs/SECURITY.md](../SECURITY.md)
