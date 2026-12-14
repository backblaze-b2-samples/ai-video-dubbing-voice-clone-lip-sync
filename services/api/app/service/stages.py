"""Stage implementations. Each reads its inputs from B2 (cached in the job's
scratch dir), writes one output with a sha256, and returns a StageOutput the
runner records in the manifest."""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from app.config.models import VOICE_MODEL, get_model
from app.repo import dubbing_keys as keys
from app.repo import media_ffmpeg as media
from app.repo.dubbing_store import sha256_file
from app.types import (
    ConsentRef,
    DubbingManifest,
    SpeechText,
    TimedSegment,
    TranslationDoc,
    VariantRecord,
)
from app.types.dubbing import TBDUB_MODEL

AI_LABEL = "AI-dubbed"


@dataclass
class StageOutput:
    key: str
    sha256: str
    size: int
    model: str | None = None
    revision: str | None = None
    license: str | None = None


@dataclass
class StageContext:
    pipeline: object
    work: Path
    _consent: ConsentRef | None = None
    _tone: object = None
    cache: dict = field(default_factory=dict)
    # Set by the runner per stage: report(fraction 0..1, detail) for long stages.
    report: Callable[[float, str | None], None] = lambda _fraction, _detail=None: None

    @property
    def store(self):
        return self.pipeline.store

    @property
    def adapters(self):
        return self.pipeline.adapters

    def local(self, key: str, name: str) -> Path:
        path = self.work / name
        if not path.exists():
            self.store.download(key, path)
        return path

    def consent_ref(self, m: DubbingManifest) -> ConsentRef:
        """Re-run the consent gate once per run, before any voice model loads."""
        if self._consent is None:
            self._consent = self.pipeline.consent.verify(m.speaker_id)
            m.consent = self._consent
        return self._consent

    def tone(self, m: DubbingManifest):
        """The speaker's tone color, extracted ONLY from the consented reference."""
        if self._tone is None:
            consent = self.consent_ref(m)
            ext = consent.reference_key.rsplit(".", 1)[-1]
            reference = self.local(consent.reference_key, f"reference.{ext}")
            self._tone = self.adapters.voice.prepare(reference, consent.reference_key, self.work)
        return self._tone


def ai_tags(video_id: str, language: str) -> dict[str, str]:
    """MP4 container tags written on every variant (read back by tests)."""
    return {"comment": AI_LABEL, "ai_dubbed": "true", "ai_label": AI_LABEL,
            "source_video_id": video_id, "language": language}


def _put_json(ctx: StageContext, key: str, doc, meta: dict[str, str]) -> tuple[str, int]:
    body = json.dumps(doc.model_dump(mode="json"), ensure_ascii=False, indent=2).encode()
    return ctx.store.put_bytes(key, body, "application/json", meta), len(body)


def _spec_fields(model_id: str) -> tuple[str, str]:
    spec = get_model(model_id)
    return spec.revision, spec.license


def run_extract(ctx: StageContext, m: DubbingManifest, _lang) -> StageOutput:
    src = ctx.local(m.source.key, f"source.{m.source.key.rsplit('.', 1)[-1]}")
    info = media.probe(src)
    if not info.has_audio:
        raise RuntimeError("the source video has no audio track")
    m.source.sha256 = sha256_file(src)
    m.source.duration_s = round(info.duration_s, 3)
    m.source.fps = info.fps
    wav = media.extract_audio(src, ctx.work / "source-audio.wav")
    key = keys.source_audio_key(m.video_id)
    digest, size = ctx.store.put_file(key, wav, "audio/wav", {"video-id": m.video_id})
    return StageOutput(key, digest, size, model="ffmpeg")


def run_transcribe(ctx: StageContext, m: DubbingManifest, _lang) -> StageOutput:
    asr = ctx.adapters.asr
    wav = ctx.local(keys.source_audio_key(m.video_id), "source-audio.wav")
    detected, segments = asr.transcribe(str(wav), m.source_lang)
    if not segments:
        raise RuntimeError("no speech was found in the source audio")
    m.source_lang = m.source_lang or detected
    doc = SpeechText(language=m.source_lang, model=asr.model_id, segments=[
        TimedSegment(index=i, start=round(s, 3), end=round(e, 3), text=t)
        for i, (s, e, t) in enumerate(segments)
    ])
    key = keys.speech_text_key(m.video_id)
    digest, size = _put_json(ctx, key, doc, {"video-id": m.video_id})
    rev, lic = _spec_fields(asr.model_id)
    return StageOutput(key, digest, size, asr.model_id, rev, lic)


def run_translate(ctx: StageContext, m: DubbingManifest, lang: str) -> StageOutput:
    speech = SpeechText.model_validate_json(ctx.store.get_bytes(keys.speech_text_key(m.video_id)))
    texts = [s.text for s in speech.segments]
    if lang == speech.language:
        model, out, rev, lic = "identity", texts, None, None
    else:
        translator = ctx.adapters.translators[m.translator]
        out = translator.translate(texts, speech.language, lang)
        model = translator.model_id
        rev, lic = _spec_fields(model)
    doc = TranslationDoc(source_language=speech.language, language=lang, model=model, segments=[
        TimedSegment(index=s.index, start=s.start, end=s.end, text=t)
        for s, t in zip(speech.segments, out, strict=True)
    ])
    key = keys.translation_key(m.video_id, lang)
    digest, size = _put_json(ctx, key, doc, {"video-id": m.video_id, "language": lang})
    return StageOutput(key, digest, size, model, rev, lic)


def run_voice(ctx: StageContext, m: DubbingManifest, lang: str) -> StageOutput:
    consent = ctx.consent_ref(m)  # the gate, before any voice model loads
    voice = ctx.adapters.voice
    tone = ctx.tone(m)
    doc = TranslationDoc.model_validate_json(
        ctx.store.get_bytes(keys.translation_key(m.video_id, lang)))
    total = m.source.duration_s
    placements: list[tuple[float, Path]] = []
    for i, seg in enumerate(doc.segments):
        next_start = doc.segments[i + 1].start if i + 1 < len(doc.segments) else total
        slot = max(0.2, min(next_start, total) - seg.start)
        raw = voice.speak(seg.text, lang, tone, ctx.work / f"{lang}-raw-{i:04d}.wav", ctx.work)
        norm = media.to_wav(raw, ctx.work / f"{lang}-norm-{i:04d}.wav")
        fitted = ctx.work / f"{lang}-fit-{i:04d}.wav"
        media.time_fit(norm, slot, fitted)
        placements.append((seg.start, fitted))
        ctx.report((i + 1) / len(doc.segments), f"segment {i + 1}/{len(doc.segments)}")
    track = media.assemble_track(placements, total, ctx.work / f"{lang}-audio.wav")
    key = keys.audio_key(m.video_id, lang)
    digest, size = ctx.store.put_file(key, track, "audio/wav", {
        "ai-generated": "true", "video-id": m.video_id, "language": lang,
        "speaker-id": m.speaker_id, "consent-sha256": consent.sha256,
    })
    melo, ov = get_model(f"melotts-{lang}"), get_model(VOICE_MODEL)
    return StageOutput(key, digest, size, f"{melo.id}+{ov.id}",
                       f"{melo.revision}+{ov.revision}", ov.license)


def lipsync_warning(device: str, lang: str) -> str:
    return (f"lip sync unavailable on {device}: the {lang} variant is the dubbed audio on "
            "the original video (no CUDA or MPS; set LIPSYNC_ALLOW_CPU=1 to force a slow CPU run)")


def run_lipsync(ctx: StageContext, m: DubbingManifest, lang: str) -> StageOutput:
    a = ctx.adapters
    src = ctx.local(m.source.key, f"source.{m.source.key.rsplit('.', 1)[-1]}")
    audio = ctx.local(keys.audio_key(m.video_id, lang), f"{lang}-audio.wav")
    out = ctx.work / f"{lang}.mp4"
    tags = ai_tags(m.video_id, lang)
    use_tbdub = m.lip_sync and m.lip_sync_model == TBDUB_MODEL
    lip_synced = m.lip_sync and (use_tbdub or a.lipsync_available)
    if use_tbdub:
        if "tbdub-video" not in ctx.cache:
            reason = a.lipsync_unavailable_reason(TBDUB_MODEL)
            if reason:
                raise RuntimeError(reason)
            ctx.cache["tbdub-video"] = a.tbdub.prepare_video(src, ctx.work / "source-25fps.mp4")
        video = a.tbdub.render(ctx.cache["tbdub-video"], audio, ctx.work / f"{lang}-tbdub")
        media.mux(video, audio, out, tags, m.source.duration_s or None)
        model = TBDUB_MODEL
        rev, lic = _spec_fields(model)
    elif lip_synced:
        fps = a.lipsync.render(src, audio, ctx.work / f"{lang}-frames", ctx.work,
                               on_progress=ctx.report)
        media.encode_frames(ctx.work / f"{lang}-frames", fps, audio, out, tags)
        model = a.lipsync.model_id
        rev, lic = _spec_fields(model)
    else:
        media.mux(src, audio, out, tags, m.source.duration_s or None)
        model, rev, lic = "ffmpeg-mux", None, None
        if m.lip_sync:
            warning = lipsync_warning(a.device, lang)
            if warning not in m.warnings:
                m.warnings.append(warning)
    key = keys.variant_key(m.video_id, lang)
    digest, size = ctx.store.put_file(key, out, "video/mp4", {
        "ai-dubbed": "true", "ai-label": AI_LABEL, "video-id": m.video_id, "language": lang,
        "speaker-id": m.speaker_id, "consent-sha256": m.consent.sha256,
        "lip-synced": "true" if lip_synced else "false",
    })
    m.variants = [v for v in m.variants if v.language != lang] + [VariantRecord(
        language=lang, key=key, sha256=digest, size_bytes=size, lip_synced=lip_synced)]
    return StageOutput(key, digest, size, model, rev, lic)


RUNNERS = {
    "extract": run_extract,
    "transcribe": run_transcribe,
    "translate": run_translate,
    "voice": run_voice,
    "lipsync": run_lipsync,
}
