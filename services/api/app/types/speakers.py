"""Speakers, consent records, upload requests and the model catalog."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.types.base import ResponseModel
from app.types.dubbing import SLUG_PATTERN, LipSyncModelId

CONSENT_SCOPE = "Voice cloning for AI dubbing of videos processed by this app."


class ConsentRecord(ResponseModel):
    """`dubbing/consent/<speaker-id>/consent.json`. Evidence: never rewritten,
    only revoked."""

    speaker_id: str
    display_name: str
    consent_statement: str
    scope: str = CONSENT_SCOPE
    signed_by: str
    signed_at: str
    reference_key: str
    reference_sha256: str
    created_at: datetime
    revoked_at: datetime | None = None


class SpeakerSummary(ResponseModel):
    speaker_id: str
    display_name: str
    signed_at: str
    revoked: bool
    reference_key: str


class ReferenceUploadRequest(BaseModel):
    speaker_id: str = Field(pattern=SLUG_PATTERN)
    filename: str
    content_type: str
    size_bytes: int


class SourceUploadRequest(BaseModel):
    video_id: str = Field(pattern=SLUG_PATTERN)
    filename: str
    content_type: str
    size_bytes: int


class CreateSpeakerRequest(BaseModel):
    speaker_id: str = Field(pattern=SLUG_PATTERN)
    display_name: str = Field(min_length=1, max_length=120)
    reference_key: str
    consent_statement: str = Field(max_length=4000)
    signed_by: str = Field(max_length=200)
    signed_at: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    confirm_consent: Literal[True] = Field(
        description="The 'I am the speaker, or I hold the speaker's written consent' box."
    )


class ModelInfo(ResponseModel):
    id: str
    stage: str
    role: str
    source: str
    revision: str
    license: str
    language: str | None
    loaded: bool


class LipSyncModelInfo(ResponseModel):
    id: LipSyncModelId
    available: bool
    reason: str | None


class ModelCatalog(ResponseModel):
    stages: list[ModelInfo]
    languages: list[str]
    translator: str
    device: str
    lipsync_available: bool
    default_lip_sync_model: LipSyncModelId
    lip_sync_models: list[LipSyncModelInfo]
    review_link_ttl_seconds: int
