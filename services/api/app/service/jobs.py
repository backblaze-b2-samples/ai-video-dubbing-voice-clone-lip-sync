"""Dubbing job lifecycle: create, read, run/resume, edit, re-render, delete."""

import functools
import json
from datetime import UTC, datetime

from app.config import settings
from app.config.models import TARGET_LANGUAGES, TRANSLATORS
from app.repo import dubbing_keys as keys
from app.service.errors import ConflictError, ConsentError, DubbingError, NotFoundError
from app.service.pipeline import find_record, initial_stages
from app.service.review import review_links
from app.types import (
    ConsentRef,
    CreateJobRequest,
    DeleteJobResponse,
    DubbingManifest,
    JobSummary,
    JobView,
    ReviewLink,
    SourceInfo,
    SpeechText,
    TranslationDoc,
    TranslationEdit,
)

_NO_CONSENT = ConsentRef(key="", sha256="", reference_key="", reference_sha256="", signed_at="")


class JobService:
    def __init__(self, store, manifests, consent, sources, queue):
        self.store = store
        self.manifests = manifests
        self.consent = consent
        self.sources = sources
        self.queue = queue

    # --- create / run -----------------------------------------------------

    def create(self, req: CreateJobRequest) -> JobView:
        langs = list(dict.fromkeys(req.target_languages))
        bad = [lang for lang in langs if lang not in TARGET_LANGUAGES]
        if bad:
            raise DubbingError(f"unsupported target language(s) {bad}; supported: "
                               f"{', '.join(TARGET_LANGUAGES)}", code="bad_language")
        translator = req.translator or settings.translator
        if translator not in TRANSLATORS:
            raise DubbingError(f"translator must be one of {TRANSLATORS}", code="bad_translator")
        if self.manifests.read(req.video_id) is not None:
            raise ConflictError(f"a job for {req.video_id} already exists", code="job_exists")
        head = self.sources.verify_source(req.video_id, req.source_key)
        now = datetime.now(UTC)
        manifest = DubbingManifest(
            video_id=req.video_id,
            source=SourceInfo(key=req.source_key, sha256="", duration_s=0.0, fps=0.0,
                              size_bytes=head.size),
            speaker_id=req.speaker_id, consent=_NO_CONSENT, source_lang=req.source_lang or None,
            target_languages=langs, translator=translator, lip_sync=req.lip_sync,
            lip_sync_model=req.lip_sync_model,
            stages=initial_stages(langs), created_at=now, updated_at=now,
        )
        try:
            manifest.consent = self.consent.verify(req.speaker_id)
        except ConsentError as e:
            manifest.status = "refused"
            manifest.warnings.append(f"error: {e.detail}")
            self.manifests.write(manifest)
            raise
        self.manifests.write(manifest)
        self.queue.enqueue(req.video_id)
        return self.view(req.video_id)

    def run(self, video_id: str) -> JobView:
        manifest = self._manifest(video_id)
        self._not_busy(video_id)
        try:
            consent = self.consent.verify(manifest.speaker_id)
        except ConsentError as refusal:
            self.manifests.update(video_id, functools.partial(self._refuse, e=refusal))
            raise
        self.manifests.update(video_id, lambda m: self._queued(m, consent))
        self.queue.enqueue(video_id)
        return self.view(video_id)

    @staticmethod
    def _refuse(m: DubbingManifest, e: ConsentError) -> None:
        m.status = "refused"
        m.warnings = [w for w in m.warnings if not w.startswith("error: ")] + [f"error: {e.detail}"]

    @staticmethod
    def _queued(m: DubbingManifest, consent: ConsentRef) -> None:
        m.status = "queued"
        m.consent = consent

    # --- read -------------------------------------------------------------

    def _manifest(self, video_id: str) -> DubbingManifest:
        m = self.manifests.read(keys.validate_slug(video_id, "video_id"))
        if m is None:
            raise NotFoundError(f"job {video_id} not found")
        return m

    def _not_busy(self, video_id: str) -> None:
        if self.queue.is_busy(video_id):
            raise ConflictError(f"job {video_id} is running; wait for it to finish",
                                code="job_running")

    def _json(self, key: str, model):
        try:
            return model.model_validate_json(self.store.get_bytes(key))
        except FileNotFoundError:
            return None

    def view(self, video_id: str) -> JobView:
        m = self._manifest(video_id)
        translations = {}
        for lang in m.target_languages:
            doc = self._json(keys.translation_key(video_id, lang), TranslationDoc)
            if doc is not None:
                translations[lang] = doc
        return JobView(manifest=m, live=self.queue.live(video_id),
                       speech_text=self._json(keys.speech_text_key(video_id), SpeechText),
                       translations=translations)

    def list_jobs(self, status: str | None = None) -> list[JobSummary]:
        out = []
        for m in self.manifests.list():
            if status and m.status != status:
                continue
            out.append(JobSummary(
                video_id=m.video_id, speaker_id=m.speaker_id, languages=m.target_languages,
                status=m.status, stages_done=sum(s.status == "done" for s in m.stages),
                stages_total=len(m.stages), updated_at=m.updated_at,
            ))
        return out

    # --- edit / re-render -------------------------------------------------

    def _language(self, m: DubbingManifest, lang: str) -> str:
        if lang not in m.target_languages:
            raise NotFoundError(f"job {m.video_id} has no {lang} target", code="no_language")
        return lang

    def edit_translation(self, video_id: str, lang: str, edit: TranslationEdit) -> JobView:
        m = self._manifest(video_id)
        self._language(m, lang)
        self._not_busy(video_id)
        key = keys.translation_key(video_id, lang)
        doc = self._json(key, TranslationDoc)
        if doc is None:
            raise ConflictError(f"{lang} has no translation yet; run the job first",
                                code="no_translation")
        by_index = {s.index: s for s in doc.segments}
        for change in edit.segments:
            if change.index not in by_index:
                raise DubbingError(f"segment {change.index} does not exist", code="bad_segment")
            by_index[change.index].text = change.text.strip()
        doc.edited = True
        body = json.dumps(doc.model_dump(mode="json"), ensure_ascii=False, indent=2).encode()
        digest = self.store.put_bytes(key, body, "application/json",
                                      {"video-id": video_id, "language": lang, "edited": "true"})

        def mark(manifest: DubbingManifest) -> None:
            record = find_record(manifest, "translate", lang)
            record.status, record.output_key = "done", key
            record.sha256, record.size_bytes = digest, len(body)
            record.finished_at = datetime.now(UTC)
            for stage in ("voice", "lipsync"):
                find_record(manifest, stage, lang).status = "stale"
            if manifest.status == "succeeded":
                manifest.status = "partial"

        self.manifests.update(video_id, mark)
        return self.view(video_id)

    def rerender(self, video_id: str, lang: str) -> JobView:
        m = self._manifest(video_id)
        self._language(m, lang)
        self._not_busy(video_id)
        if find_record(m, "translate", lang).status != "done":
            raise ConflictError(f"{lang} has no finished translation; run the job first",
                                code="no_translation")
        consent = self.consent.verify(m.speaker_id)
        variant = keys.variant_key(video_id, lang)
        if self.store.head(variant) is not None:
            self.store.delete(variant)  # drop the stale variant before re-rendering

        def mark(manifest: DubbingManifest) -> None:
            for stage in ("voice", "lipsync"):
                find_record(manifest, stage, lang).status = "stale"
            manifest.variants = [v for v in manifest.variants if v.language != lang]
            manifest.consent = consent
            manifest.status = "queued"

        self.manifests.update(video_id, mark)
        self.queue.enqueue(video_id, [lang])
        return self.view(video_id)

    # --- links / delete ---------------------------------------------------

    def review_links(self, video_id: str, ttl_seconds: int | None) -> list[ReviewLink]:
        return review_links(self.store, self._manifest(video_id), ttl_seconds)

    def delete(self, video_id: str) -> DeleteJobResponse:
        self._manifest(video_id)
        self._not_busy(video_id)
        deleted: list[str] = []
        for prefix in keys.job_object_prefixes(video_id):
            for head in self.store.list(prefix):
                self.store.delete(head.key)
                deleted.append(head.key)
        deleted.append(self.manifests.delete(video_id))
        return DeleteJobResponse(video_id=video_id, deleted_keys=deleted)
