"""Presigned review links for language variants (no public bucket needed)."""

from datetime import UTC, datetime, timedelta

from app.config import settings
from app.service.errors import NotFoundError
from app.types import DubbingManifest, ReviewLink

MIN_TTL_SECONDS = 60
MAX_TTL_SECONDS = 7 * 24 * 3600  # SigV4 presigned URLs cannot outlive 7 days


def clamp_ttl(seconds: int | None) -> int:
    value = settings.review_link_ttl_seconds if seconds is None else int(seconds)
    return max(MIN_TTL_SECONDS, min(MAX_TTL_SECONDS, value))


def review_links(store, manifest: DubbingManifest, ttl_seconds: int | None) -> list[ReviewLink]:
    ttl = clamp_ttl(ttl_seconds)
    expires_at = datetime.now(UTC) + timedelta(seconds=ttl)
    links: list[ReviewLink] = []
    for variant in sorted(manifest.variants, key=lambda v: v.language):
        if store.head(variant.key) is None:
            continue
        filename = f"{manifest.video_id}-{variant.language}-{variant.ai_label}.mp4"
        links.append(ReviewLink(
            language=variant.language,
            url=store.presign_get(variant.key, ttl, filename=filename, inline=True),
            expires_at=expires_at, key=variant.key, ai_label=variant.ai_label,
            lip_synced=variant.lip_synced,
        ))
    if not links:
        raise NotFoundError(f"job {manifest.video_id} has no variants yet", code="no_variants")
    return links
