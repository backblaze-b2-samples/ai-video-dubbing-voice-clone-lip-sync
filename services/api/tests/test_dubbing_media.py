"""Key layout, segment time-fit math, track assembly, AI labels, TTL clamping."""

import pytest

from app.repo import dubbing_keys as keys
from app.repo import media_ffmpeg as media
from app.service.review import MAX_TTL_SECONDS, MIN_TTL_SECONDS, clamp_ttl
from app.service.stages import ai_tags
from tests.fakes import wav_bytes


def test_key_layout():
    assert keys.source_key("demo-intro", "mp4") == "dubbing/sources/demo-intro/source.mp4"
    assert keys.reference_key("host-1", "wav") == "dubbing/consent/host-1/reference.wav"
    assert keys.consent_key("host-1") == "dubbing/consent/host-1/consent.json"
    assert keys.source_audio_key("v") == "dubbing/jobs/v/source-audio.wav"
    assert keys.speech_text_key("v") == "dubbing/jobs/v/speech-text.json"
    assert keys.translation_key("v", "es") == "dubbing/jobs/v/es/translation.json"
    assert keys.audio_key("v", "fr") == "dubbing/jobs/v/fr/audio.wav"
    assert keys.variant_key("v", "ja") == "dubbing/variants/v/ja.mp4"
    assert keys.manifest_key("v") == "dubbing/manifests/v.json"
    assert keys.parse_variant_key("dubbing/variants/v/es.mp4") == ("v", "es")
    assert keys.parse_variant_key("dubbing/variants/v/es.wav") is None
    assert not any("consent" in p for p in keys.job_object_prefixes("v"))


@pytest.mark.parametrize("bad", ["", "Demo", "-lead", "a" * 64, "a/b", "a_b", "../x"])
def test_ids_are_validated(bad):
    with pytest.raises(keys.InvalidIdError):
        keys.source_key(bad, "mp4")


def test_languages_are_validated():
    with pytest.raises(keys.InvalidIdError):
        keys.audio_key("v", "de")


@pytest.mark.parametrize(("actual", "target", "tempo"), [
    (2.0, 2.0, 1.0), (2.2, 2.0, 1.1), (4.0, 2.0, 1.25), (1.0, 2.0, 0.8), (1.8, 2.0, 0.9),
    (1.0, 0.0, 1.0),
])
def test_tempo_is_clamped(actual, target, tempo):
    assert media.tempo_for(actual, target) == pytest.approx(tempo)


@pytest.mark.parametrize(("seconds", "slot"), [(1.0, 1.5), (2.0, 1.0), (1.0, 0.9)])
def test_time_fit_lands_exactly_on_the_slot(tmp_path, seconds, slot):
    src = tmp_path / "in.wav"
    src.write_bytes(wav_bytes(seconds, media.SPEECH_RATE))
    result = media.time_fit(src, slot, tmp_path / "out.wav")
    assert media.wav_duration(tmp_path / "out.wav") == pytest.approx(slot, abs=0.02)
    assert result.trimmed == (seconds / result.tempo > slot + 1e-3)


def test_assemble_track_matches_source_duration(tmp_path):
    seg = tmp_path / "seg.wav"
    seg.write_bytes(wav_bytes(0.5, media.SPEECH_RATE))
    out = media.assemble_track([(0.25, seg), (1.9, seg)], 2.0, tmp_path / "track.wav")
    assert media.wav_duration(out) == pytest.approx(2.0, abs=1e-3)


def test_ai_labels_round_trip_on_a_real_mp4(tmp_path):
    clip = media.make_test_clip(tmp_path / "clip.mp4", seconds=1.0)
    info = media.probe(clip)
    assert info.has_video and info.has_audio and info.fps == 10.0
    audio = tmp_path / "a.wav"
    audio.write_bytes(wav_bytes(1.0, media.SPEECH_RATE))
    out = media.mux(clip, audio, tmp_path / "out.mp4", ai_tags("demo", "es"), 1.0)
    tags = media.read_container_tags(out)
    assert tags["comment"] == "AI-dubbed"
    assert tags["ai_dubbed"] == "true"
    assert tags["ai_label"] == "AI-dubbed"
    assert tags["source_video_id"] == "demo"
    assert tags["language"] == "es"


def test_unlabelled_mp4_has_no_ai_tags(tmp_path):
    tags = media.read_container_tags(media.make_test_clip(tmp_path / "c.mp4"))
    assert "ai_dubbed" not in tags


@pytest.mark.parametrize(("asked", "got"), [
    (0, MIN_TTL_SECONDS), (900, 900), (3600, 3600), (10**9, MAX_TTL_SECONDS), (None, 3600),
])
def test_ttl_is_clamped(asked, got):
    assert clamp_ttl(asked) == got
