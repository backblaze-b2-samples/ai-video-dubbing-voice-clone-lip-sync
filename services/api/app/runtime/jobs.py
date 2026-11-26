"""Dubbing jobs: create, list, read, run/resume, edit, re-render, links, delete."""

from fastapi import APIRouter

from app.runtime.http_errors import service_errors
from app.service.container import get_services
from app.types import (
    CreateJobRequest,
    DeleteJobResponse,
    JobSummary,
    JobView,
    ReviewLink,
    ReviewLinkRequest,
    TranslationEdit,
)

router = APIRouter()


@router.post("/jobs", response_model=JobView, status_code=202)
def create_job(req: CreateJobRequest):
    """Verify the uploaded source and the speaker's consent, then queue the job.
    Without a valid consent record this answers 409 before any model loads."""
    with service_errors():
        return get_services().jobs.create(req)


@router.get("/jobs", response_model=list[JobSummary])
def list_jobs(status: str | None = None):
    with service_errors():
        return get_services().jobs.list_jobs(status)


@router.get("/jobs/{video_id}", response_model=JobView)
def get_job(video_id: str):
    with service_errors():
        return get_services().jobs.view(video_id)


@router.post("/jobs/{video_id}/run", response_model=JobView, status_code=202)
def run_job(video_id: str):
    """Run or resume: finished stages whose outputs still match are skipped."""
    with service_errors():
        return get_services().jobs.run(video_id)


@router.put("/jobs/{video_id}/languages/{lang}/translation", response_model=JobView)
def edit_translation(video_id: str, lang: str, edit: TranslationEdit):
    """Save edited segments; that language's audio and variant become stale."""
    with service_errors():
        return get_services().jobs.edit_translation(video_id, lang, edit)


@router.post("/jobs/{video_id}/languages/{lang}/rerender", response_model=JobView,
             status_code=202)
def rerender_language(video_id: str, lang: str):
    """Re-run voice and lip sync for one language only."""
    with service_errors():
        return get_services().jobs.rerender(video_id, lang)


@router.post("/jobs/{video_id}/review-links", response_model=list[ReviewLink])
def create_review_links(video_id: str, req: ReviewLinkRequest):
    """Presigned GET links per variant; the lifetime is clamped to 60 s..7 days."""
    with service_errors():
        return get_services().jobs.review_links(video_id, req.expires_in_seconds)


@router.delete("/jobs/{video_id}", response_model=DeleteJobResponse)
def delete_job(video_id: str):
    """Delete the job's source, stage outputs, variants and manifest.
    Consent records are never touched."""
    with service_errors():
        return get_services().jobs.delete(video_id)
