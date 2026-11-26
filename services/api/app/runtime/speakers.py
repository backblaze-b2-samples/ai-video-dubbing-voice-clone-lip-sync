"""Consented speakers: reference upload, consent record, revoke."""

from fastapi import APIRouter

from app.runtime.http_errors import service_errors
from app.service.container import get_services
from app.types import (
    ConsentRecord,
    CreateSpeakerRequest,
    PresignUploadResponse,
    ReferenceUploadRequest,
    SpeakerSummary,
)

router = APIRouter()


@router.get("/speakers", response_model=list[SpeakerSummary])
def list_speakers():
    with service_errors():
        return get_services().consent.list_speakers()


@router.post("/speakers/reference-upload", response_model=PresignUploadResponse)
def presign_reference(req: ReferenceUploadRequest):
    """Presigned PUT for the speaker's reference sample (wav, mp3 or m4a)."""
    with service_errors():
        return get_services().consent.presign_reference(req)


@router.post("/speakers", response_model=ConsentRecord, status_code=201)
def create_speaker(req: CreateSpeakerRequest):
    """Store the written consent record next to the uploaded reference sample."""
    with service_errors():
        return get_services().consent.create(req)


@router.get("/speakers/{speaker_id}", response_model=ConsentRecord)
def get_speaker(speaker_id: str):
    with service_errors():
        return get_services().consent.get(speaker_id)


@router.post("/speakers/{speaker_id}/revoke", response_model=ConsentRecord)
def revoke_speaker(speaker_id: str):
    """Revoke consent: sets `revoked_at` and deletes the reference sample.
    Existing variants keep the record of the consent valid when they were made."""
    with service_errors():
        return get_services().consent.revoke(speaker_id)
