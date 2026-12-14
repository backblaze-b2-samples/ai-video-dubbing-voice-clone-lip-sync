"""Saved lip-sync choices, catalog availability, and tagged variants."""

import json

from app.config import settings
from app.repo import dubbing_keys as keys
from app.repo import media_ffmpeg as media
from app.service.pipeline import find_record
from app.types import CreateJobRequest
from tests.fakes import seed_source, seed_speaker

TBDUB = "tbdub-v1.1-student"
MUSETALK = "musetalk-1.5"


class FakeTBDub:
    model_id = TBDUB
    loaded = False
    loads = 0

    def __init__(self, reason=None):
        self.reason = reason
        self.prepared = []
        self.rendered = []

    def unavailable_reason(self):
        return self.reason

    def prepare_video(self, video, output):
        self.prepared.append(video)
        return media.normalize_video(video, output, fps=25)

    def render(self, video, audio, scratch):
        self.rendered.append((video, audio, scratch))
        return video


def create_job(services, tmp_path, **options):
    seed_speaker(services)
    return services.jobs.create(CreateJobRequest(
        video_id="demo-intro", source_key=seed_source(services, tmp_path),
        speaker_id="host-1", target_languages=["es", "fr"], **options,
    )).manifest


def test_missing_job_field_preserves_musetalk(services, tmp_path):
    manifest = create_job(services, tmp_path)
    assert manifest.lip_sync_model == MUSETALK
    key = keys.manifest_key(manifest.video_id)
    legacy = manifest.model_dump(mode="json", exclude={"lip_sync_model"})
    services.store.put_bytes(key, json.dumps(legacy).encode(), "application/json")
    assert services.manifests.read(manifest.video_id).lip_sync_model == MUSETALK


async def test_api_rejects_unknown_lipsync_model(client, services):
    response = await client.post("/jobs", json={
        "video_id": "demo-intro", "source_key": keys.source_key("demo-intro", "mp4"),
        "speaker_id": "host-1", "target_languages": ["es"], "lip_sync_model": "unknown",
    })
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "lip_sync_model"]
    assert not services.store.calls


async def test_catalog_reports_each_models_availability(client, services):
    services.adapters.tbdub = FakeTBDub("Install the Python 3.10 runtime.")
    services.adapters.lipsync_available = True
    response = await client.get("/models")
    catalog = response.json()
    assert response.status_code == 200
    assert catalog["default_lip_sync_model"] == TBDUB
    assert {row["id"]: (row["available"], row["reason"])
            for row in catalog["lip_sync_models"]} == {
        TBDUB: (False, "Install the Python 3.10 runtime."), MUSETALK: (True, None),
    }


def test_resume_and_rerender_use_saved_tbdub_and_publish_tagged_mp4(
        services, tmp_path, monkeypatch):
    tbdub = FakeTBDub()
    services.adapters.tbdub = tbdub
    services.adapters.lipsync_available = True
    monkeypatch.setattr(settings, "dubbing_stop_after", "voice")
    manifest = create_job(services, tmp_path, lip_sync_model=TBDUB)
    assert manifest.lip_sync_model == TBDUB
    assert not tbdub.rendered

    monkeypatch.setattr(settings, "dubbing_stop_after", "")
    manifest = services.jobs.run(manifest.video_id).manifest
    assert manifest.status == "succeeded", manifest.warnings
    assert len(tbdub.prepared) == 1
    assert [scratch.name for _, _, scratch in tbdub.rendered] == ["es-tbdub", "fr-tbdub"]
    assert len({video for video, _, _ in tbdub.rendered}) == 1
    assert all(audio.name == f"{lang}-audio.wav"
               for lang, (_, audio, _) in zip(("es", "fr"), tbdub.rendered, strict=True))

    manifest = services.jobs.rerender(manifest.video_id, "es").manifest
    assert manifest.status == "succeeded"
    assert len(tbdub.rendered) == 3
    assert tbdub.rendered[-1][2].name == "es-tbdub"
    assert services.adapters.lipsync.loads == 0
    record = find_record(manifest, "lipsync", "es")
    assert (record.model, record.model_revision, record.model_license) == (
        TBDUB, "b1ac43698859d35bca475301834be9d6133472e2", "apache-2.0",
    )
    key = keys.variant_key(manifest.video_id, "es")
    assert services.store.head(key).metadata["ai-dubbed"] == "true"
    variant = tmp_path / "variant.mp4"
    variant.write_bytes(services.store.get_bytes(key))
    assert media.probe(variant).fps == 25
    assert media.probe(variant).has_audio
    assert media.read_container_tags(variant)["ai_label"] == "AI-dubbed"


def test_unavailable_tbdub_fails_instead_of_muxing(services, tmp_path):
    services.adapters.tbdub = FakeTBDub("Set TBDUB_PYTHON to the Python 3.10 interpreter.")
    manifest = create_job(services, tmp_path, lip_sync_model=TBDUB)
    assert not manifest.variants
    record = find_record(manifest, "lipsync", "es")
    assert record.status == "failed"
    assert "Set TBDUB_PYTHON" in record.error


def test_lipsync_off_skips_unavailable_tbdub(services, tmp_path):
    services.adapters.tbdub = FakeTBDub("Missing runtime.")
    manifest = create_job(services, tmp_path, lip_sync_model=TBDUB, lip_sync=False)
    assert manifest.lip_sync_model == TBDUB
    assert manifest.status == "succeeded"
    assert all(not v.lip_synced for v in manifest.variants)
    assert not services.adapters.tbdub.rendered
