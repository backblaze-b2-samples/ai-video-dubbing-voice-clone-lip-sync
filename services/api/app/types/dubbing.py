"""The dubbing job: manifest (primary entity), stage records, variants, job views."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.types.base import ResponseModel

StageName = Literal["extract", "transcribe", "translate", "voice", "lipsync"]
StageStatus = Literal["pending", "running", "done", "failed", "stale"]
JobStatus = Literal["queued", "running", "succeeded", "failed", "refused", "partial"]
TranslatorId = Literal["madlad400-3b-mt", "m2m100-1.2b"]
LipSyncModelId = Literal["tbdub-v1.1-student", "musetalk-1.5"]
TBDUB_MODEL: LipSyncModelId = "tbdub-v1.1-student"
MUSETALK_MODEL: LipSyncModelId = "musetalk-1.5"

SLUG_PATTERN = r"^[a-z0-9][a-z0-9-]{0,62}$"


class SourceInfo(ResponseModel):
    key: str
    sha256: str
    duration_s: float
    fps: float
    size_bytes: int


class ConsentRef(ResponseModel):
    """The consent record a job's voice was cloned under, frozen at job time."""

    key: str
    sha256: str
    reference_key: str
    reference_sha256: str
    signed_at: str


class StageRecord(ResponseModel):
    stage: StageName
    language: str | None = Field(default=None, description="Null for shared stages.")
    status: StageStatus = "pending"
    output_key: str | None = None
    sha256: str | None = None
    size_bytes: int | None = None
    model: str | None = None
    model_revision: str | None = None
    model_license: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    seconds: float | None = None
    error: str | None = None


class VariantRecord(ResponseModel):
    language: str
    key: str
    sha256: str
    size_bytes: int
    ai_dubbed: Literal[True] = True
    ai_label: Literal["AI-dubbed"] = "AI-dubbed"
    lip_synced: bool


class DubbingManifest(ResponseModel):
    """Per-video record of every stage output, checksum, model and consent."""

    schema_version: int = 1
    video_id: str
    source: SourceInfo
    speaker_id: str
    consent: ConsentRef
    source_lang: str | None = None
    target_languages: list[str]
    translator: TranslatorId
    lip_sync: bool
    lip_sync_model: LipSyncModelId = MUSETALK_MODEL
    status: JobStatus = "queued"
    stages: list[StageRecord] = Field(default_factory=list)
    variants: list[VariantRecord] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    ai_dubbed: Literal[True] = True


class TimedSegment(ResponseModel):
    index: int
    start: float
    end: float
    text: str


class SpeechText(ResponseModel):
    """`speech-text.json`: the timed transcript of the source audio."""

    language: str
    model: str
    segments: list[TimedSegment]


class TranslationDoc(ResponseModel):
    """`<lang>/translation.json`: timed segments in the target language."""

    source_language: str
    language: str
    model: str
    edited: bool = False
    segments: list[TimedSegment]


class CreateJobRequest(BaseModel):
    video_id: str = Field(pattern=SLUG_PATTERN)
    source_key: str
    speaker_id: str = Field(pattern=SLUG_PATTERN)
    target_languages: list[str] = Field(min_length=1, max_length=6)
    source_lang: str | None = None
    translator: TranslatorId | None = None
    lip_sync: bool = True
    lip_sync_model: LipSyncModelId = Field(
        default=MUSETALK_MODEL, description="New clients should send their chosen model. "
        "Omitting this field preserves the MuseTalk behavior of legacy clients.",
    )


class JobSummary(ResponseModel):
    video_id: str
    speaker_id: str
    languages: list[str]
    status: JobStatus
    stages_done: int
    stages_total: int
    updated_at: datetime


class LiveStatus(ResponseModel):
    """In-process view of the worker, never persisted."""

    state: Literal["idle", "queued", "running"]
    current_stage: str | None = None
    current_language: str | None = None
    progress: float = Field(description="0..1 share of the job's stages finished, including "
                                        "the running stage's own share.")
    stage_progress: float | None = Field(
        default=None, description="0..1 share of the running stage done, for stages that "
                                  "report it (voice per segment, lip sync per frame).")
    stage_detail: str | None = Field(
        default=None, description="What the running stage is on, e.g. `frame 120/250`.")
    error: str | None = None


class JobView(ResponseModel):
    manifest: DubbingManifest
    live: LiveStatus
    speech_text: SpeechText | None = None
    translations: dict[str, TranslationDoc] = Field(default_factory=dict)


class SegmentEdit(BaseModel):
    index: int = Field(ge=0)
    text: str = Field(min_length=1, max_length=2000)


class TranslationEdit(BaseModel):
    segments: list[SegmentEdit] = Field(min_length=1)


class ReviewLinkRequest(BaseModel):
    expires_in_seconds: int = Field(default=3600, ge=1)


class ReviewLink(ResponseModel):
    language: str
    url: str
    expires_at: datetime
    key: str
    ai_label: str
    lip_synced: bool


class DeleteJobResponse(ResponseModel):
    video_id: str
    deleted_keys: list[str]

