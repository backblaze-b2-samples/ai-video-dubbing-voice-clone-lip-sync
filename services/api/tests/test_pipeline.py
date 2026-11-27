"""Pipeline with fake adapters and an in-memory store, through real ffmpeg."""

import pytest

from app.config import settings
from app.repo import dubbing_keys as keys
from app.repo import media_ffmpeg as media
from app.repo.dubbing_store import sha256_bytes
from app.service.pipeline import StopRequested
from app.types import CreateJobRequest
from tests.fakes import make_services, seed_source, seed_speaker


def _create(services, tmp_path, video_id="demo-intro", langs=("es", "fr"), lip_sync=True):
    seed_speaker(services)
    source = seed_source(services, tmp_path, video_id)
    return services.jobs.create(CreateJobRequest(
        video_id=video_id, source_key=source, speaker_id="host-1",
        target_languages=list(langs), lip_sync=lip_sync,
    ))


def test_full_run_writes_every_stage_and_variant(services, tmp_path):
    view = _create(services, tmp_path)
    m = view.manifest
    assert m.status == "succeeded", m.warnings
    assert m.source_lang == "en"
    assert {v.language for v in m.variants} == {"es", "fr"}
    assert all(s.status == "done" for s in m.stages)
    assert len(m.stages) == 2 + 3 * 2
    for record in m.stages:
        data = services.store.get_bytes(record.output_key)
        assert sha256_bytes(data) == record.sha256
        assert record.size_bytes == len(data)
    manifest_bytes = services.store.get_bytes(keys.manifest_key("demo-intro"))
    assert b'"ai_dubbed": true' in manifest_bytes


def test_every_variant_carries_all_three_ai_labels(services, tmp_path):
    m = _create(services, tmp_path).manifest
    for variant in m.variants:
        head = services.store.head(variant.key)
        assert head.metadata["ai-dubbed"] == "true"
        assert head.metadata["ai-label"] == "AI-dubbed"
        assert head.metadata["consent-sha256"] == m.consent.sha256
        local = tmp_path / f"check-{variant.language}.mp4"
        local.write_bytes(services.store.get_bytes(variant.key))
        tags = media.read_container_tags(local)
        assert tags["ai_dubbed"] == "true"
        assert tags["ai_label"] == "AI-dubbed"
        assert tags["language"] == variant.language
        assert variant.ai_dubbed is True and variant.ai_label == "AI-dubbed"
    for lang in ("es", "fr"):
        assert services.store.head(keys.audio_key("demo-intro", lang)).metadata[
            "ai-generated"] == "true"


def test_voice_reference_comes_only_from_the_consent_record(services, tmp_path):
    _create(services, tmp_path)
    reference = keys.reference_key("host-1", "wav")
    assert services.adapters.voice.reference_keys == [reference]
    downloaded = [k for op, k in services.store.calls if op == "download"]
    audio_inputs = [k for k in downloaded if k.endswith((".wav", ".mp3", ".m4a"))
                    and "/consent/" in k]
    assert audio_inputs == [reference]


def test_lipsync_falls_back_to_mux_without_cuda(services, tmp_path):
    m = _create(services, tmp_path).manifest
    assert services.adapters.lipsync.loads == 0
    assert all(v.lip_synced is False for v in m.variants)
    assert any("lip sync unavailable" in w for w in m.warnings)
    assert services.store.head(m.variants[0].key).metadata["lip-synced"] == "false"


def test_lipsync_runs_when_available(tmp_path):
    from app.service import container

    services = make_services(tmp_path, device="cuda", lipsync_available=True)
    container.set_services(services)
    m = _create(services, tmp_path, langs=("es",)).manifest
    assert m.status == "succeeded"
    assert services.adapters.lipsync.loads == 1
    assert m.variants[0].lip_synced is True
    assert not any("lip sync unavailable" in w for w in m.warnings)


def test_long_stages_report_progress_within_the_stage(tmp_path):
    """Voice reports per segment and lip sync per frame, so the job bar moves
    inside a stage instead of only between stages."""
    services = make_services(tmp_path, device="cuda", lipsync_available=True)
    calls = []
    services.queue._progress = lambda _vid: lambda *args: calls.append(args)
    _create(services, tmp_path, langs=("es",))
    inner = [c for c in calls if len(c) == 5]
    voice = [c for c in inner if c[0] == "voice"]
    lipsync = [c for c in inner if c[0] == "lipsync"]
    assert [c[4] for c in voice] == ["segment 1/2", "segment 2/2"]
    assert [c[4] for c in lipsync] == ["frame 1/2", "frame 2/2"]
    assert lipsync[0][3] == 0.5 and lipsync[-1][3] == 1.0
    # plan: extract, transcribe, translate, voice, lipsync -> lipsync is index 4 of 5
    assert lipsync[0][2] == pytest.approx(4.5 / 5)
    fractions = [c[2] for c in calls]
    assert fractions == sorted(fractions)


def test_live_status_exposes_the_stage_fraction(services):
    report = services.queue._progress("demo-intro")
    report("lipsync", "es", 0.9, 0.5, "frame 125/250")
    live = services.queue.live("demo-intro")
    assert live.stage_progress == 0.5 and live.stage_detail == "frame 125/250"
    assert live.progress == 0.9 and live.current_stage == "lipsync"


def test_models_are_released_between_families(services, tmp_path):
    _create(services, tmp_path)
    a = services.adapters
    assert not a.asr.loaded and not a.voice.loaded
    assert not any(t.loaded for t in a.translators.values())
    assert a.asr.loads == 1 and a.voice.loads == 1


def test_resume_skips_finished_stages(services, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "dubbing_stop_after", "translate")
    m = _create(services, tmp_path).manifest
    assert m.status == "failed"
    assert "DUBBING_STOP_AFTER" in " ".join(m.warnings)
    done = {(s.stage, s.language): s.started_at for s in m.stages if s.status == "done"}
    assert set(done) == {("extract", None), ("transcribe", None),
                         ("translate", "es"), ("translate", "fr")}

    monkeypatch.setattr(settings, "dubbing_stop_after", "")
    m = services.jobs.run("demo-intro").manifest
    assert m.status == "succeeded"
    for s in m.stages:
        if (s.stage, s.language) in done:
            assert s.started_at == done[(s.stage, s.language)]
    assert services.adapters.asr.loads == 1  # transcribe was not re-run


def test_resume_reruns_a_stage_whose_output_changed(services, tmp_path):
    _create(services, tmp_path)
    key = keys.speech_text_key("demo-intro")
    data, ct, meta, _ = services.store.objects[key]
    services.store.objects[key] = (data, ct, {**meta, "sha256": "0" * 64}, _)
    services.jobs.run("demo-intro")
    assert services.adapters.asr.loads == 2


def test_stop_requested_is_raised_by_the_runner(services, tmp_path, monkeypatch):
    _create(services, tmp_path, langs=("es",))
    monkeypatch.setattr(settings, "dubbing_stop_after", "voice")
    services.manifests.update("demo-intro", lambda m: [
        setattr(s, "status", "stale") for s in m.stages if s.stage == "voice"])
    with pytest.raises(StopRequested):
        services.pipeline.run("demo-intro")
