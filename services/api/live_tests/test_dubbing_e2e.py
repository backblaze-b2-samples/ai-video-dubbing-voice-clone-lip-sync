"""Live end-to-end dubbing run against a real B2 bucket on a GPU host.

    DUBBING_TEST_SOURCE=clip.mp4 DUBBING_TEST_REFERENCE=reference.wav \
    RUN_LIVE_B2_TESTS=1 pnpm test:live:gpu

The operator supplies a short clip (10 to 20 s, one speaker facing the camera)
and a reference sample recorded with that speaker's consent; the repository
ships no media of real people. Everything is written under a unique
`selftest-<run id>` video id and speaker id, and cleanup deletes only keys
under those ids.
"""

import hashlib
import os
import uuid
from pathlib import Path

import pytest

from app.config import settings
from app.repo import b2_client
from app.repo import dubbing_keys as keys
from app.repo import media_ffmpeg as media
from app.service.container import build_services
from app.service.errors import ConsentError
from app.types import CreateJobRequest, CreateSpeakerRequest, TranslationEdit
from app.types.dubbing import TBDUB_MODEL

pytestmark = [pytest.mark.live, pytest.mark.gpu]

SOURCE = os.environ.get("DUBBING_TEST_SOURCE")
REFERENCE = os.environ.get("DUBBING_TEST_REFERENCE")
RUN_ID = uuid.uuid4().hex[:8]
VIDEO_ID = f"selftest-{RUN_ID}"
SPEAKER_ID = f"selftest-{RUN_ID}"


@pytest.fixture(scope="module")
def services():
    if os.environ.get("RUN_LIVE_B2_TESTS") != "1" or not SOURCE or not REFERENCE:
        pytest.skip("set RUN_LIVE_B2_TESTS=1, DUBBING_TEST_SOURCE and DUBBING_TEST_REFERENCE")
    built = build_services(inline=True)
    yield built
    for prefix in [*keys.job_object_prefixes(VIDEO_ID), keys.consent_prefix(SPEAKER_ID)]:
        for head in built.store.list(prefix):
            built.store.delete(head.key)
    if built.store.head(keys.manifest_key(VIDEO_ID)) is not None:
        built.store.delete(keys.manifest_key(VIDEO_ID))


def _source_key(services) -> str:
    ext = Path(SOURCE).suffix.lstrip(".").lower()
    key = keys.source_key(VIDEO_ID, ext)
    services.store.put_file(key, SOURCE, {"mp4": "video/mp4", "mov": "video/quicktime",
                                          "webm": "video/webm"}[ext])
    return key


def test_dubbing_end_to_end(services, tmp_path, monkeypatch):
    source = _source_key(services)
    request = CreateJobRequest(video_id=VIDEO_ID, source_key=source, speaker_id=SPEAKER_ID,
                               target_languages=["es", "fr"], lip_sync=True,
                               lip_sync_model=os.getenv("DUBBING_TEST_LIPSYNC_MODEL", TBDUB_MODEL))

    # 1. No consent record: refused before any model loads.
    with pytest.raises(ConsentError) as err:
        services.jobs.create(request)
    assert err.value.code == "consent_required"
    assert services.adapters.total_loads() == 0
    services.store.delete(keys.manifest_key(VIDEO_ID))

    # 2. Consent, then a run killed after translate, then resume.
    ext = Path(REFERENCE).suffix.lstrip(".").lower()
    ref_key = keys.reference_key(SPEAKER_ID, ext)
    services.store.put_file(ref_key, REFERENCE, {"wav": "audio/wav", "mp3": "audio/mpeg",
                                                 "m4a": "audio/mp4"}[ext])
    services.consent.create(CreateSpeakerRequest(
        speaker_id=SPEAKER_ID, display_name="Self test", reference_key=ref_key,
        consent_statement="Self-test reference recorded with the speaker's consent.",
        signed_by="operator", signed_at="2026-11-26", confirm_consent=True))
    monkeypatch.setattr(settings, "dubbing_stop_after", "translate")
    first = services.jobs.create(request).manifest
    assert first.status == "failed"
    started = {(s.stage, s.language): s.started_at for s in first.stages if s.status == "done"}
    assert ("translate", "fr") in started
    monkeypatch.setattr(settings, "dubbing_stop_after", "")
    m = services.jobs.run(VIDEO_ID).manifest
    assert m.status == "succeeded", m.warnings
    for s in m.stages:
        if (s.stage, s.language) in started:
            assert s.started_at == started[(s.stage, s.language)]

    # 3. Every stage output and the manifest are in B2 with matching checksums.
    for record in m.stages:
        data = services.store.get_bytes(record.output_key)
        assert hashlib.sha256(data).hexdigest() == record.sha256
    assert services.store.head(keys.manifest_key(VIDEO_ID)) is not None

    # 4. Three AI labels on both variants; review links serve video/mp4.
    import httpx

    assert {variant.language for variant in m.variants} == {"es", "fr"}
    assert all(record.model == request.lip_sync_model for record in m.stages
               if record.stage == "lipsync")
    for variant in m.variants:
        assert variant.lip_synced
        assert services.store.head(variant.key).metadata["ai-dubbed"] == "true"
        local = services.store.download(variant.key, tmp_path / f"{variant.language}.mp4")
        assert media.read_container_tags(local)["ai_dubbed"] == "true"
        assert variant.ai_dubbed is True and variant.ai_label == "AI-dubbed"
    for link in services.jobs.review_links(VIDEO_ID, 900):
        resp = httpx.get(link.url, headers={"Range": "bytes=0-1023"})
        assert resp.status_code in (200, 206)
        assert resp.headers["content-type"] == "video/mp4"

    # 5. Edit one es segment, re-render es, fr untouched.
    fr_before = {(s.stage, s.sha256, s.finished_at) for s in m.stages if s.language == "fr"}
    services.jobs.edit_translation(VIDEO_ID, "es", TranslationEdit(
        segments=[{"index": 0, "text": "Hola, esta es una prueba."}]))
    m = services.jobs.rerender(VIDEO_ID, "es").manifest
    m = services.manifests.read(VIDEO_ID)
    assert m.status == "succeeded"
    assert {(s.stage, s.sha256, s.finished_at) for s in m.stages if s.language == "fr"} == fr_before

    # 6. B2 standards.
    client = b2_client.get_s3_client()
    assert client.meta.config.user_agent_extra == "b2ai-video-dubbing-language-variants"
    assert client.meta.endpoint_url == f"https://s3.{settings.b2_region}.backblazeb2.com"
