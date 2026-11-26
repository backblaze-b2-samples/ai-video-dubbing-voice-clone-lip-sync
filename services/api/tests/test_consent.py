"""Consent gate: missing, revoked and mismatched records refuse before any model loads."""

import pytest

from app.repo import dubbing_keys as keys
from app.service.errors import ConsentError, DubbingError
from app.types import CreateSpeakerRequest
from tests.fakes import seed_source, seed_speaker, wav_bytes

JOB = {"video_id": "demo-intro", "speaker_id": "host-1", "target_languages": ["es", "fr"],
       "lip_sync": True}


def _request(**overrides):
    base = dict(speaker_id="host-2", display_name="Host Two",
                reference_key=keys.reference_key("host-2", "wav"),
                consent_statement="I agree.", signed_by="Host Two", signed_at="2026-11-26",
                confirm_consent=True)
    return CreateSpeakerRequest(**{**base, **overrides})


def test_create_stores_the_reference_checksum(services):
    record = seed_speaker(services)
    assert record.revoked_at is None
    assert len(record.reference_sha256) == 64
    assert services.store.head(keys.consent_key("host-1")) is not None


@pytest.mark.parametrize("field", ["consent_statement", "signed_by"])
def test_create_rejects_an_empty_statement_or_signer(services, field):
    services.store.put_raw(keys.reference_key("host-2", "wav"), wav_bytes(2.0), "audio/wav")
    with pytest.raises(DubbingError) as err:
        services.consent.create(_request(**{field: "   "}))
    assert err.value.code == "consent_incomplete"


def test_create_rejects_a_reference_outside_the_speaker_prefix(services):
    with pytest.raises(DubbingError) as err:
        services.consent.create(_request(reference_key="dubbing/consent/other/reference.wav"))
    assert err.value.code == "bad_reference_key"


async def test_api_requires_the_consent_checkbox(client):
    body = _request().model_dump()
    body["confirm_consent"] = False
    resp = await client.post("/speakers", json=body)
    assert resp.status_code == 422


def test_verify_missing_revoked_and_mismatch(services):
    with pytest.raises(ConsentError) as err:
        services.consent.verify("host-1")
    assert err.value.code == "consent_required"

    seed_speaker(services)
    ref = services.consent.verify("host-1")
    assert ref.reference_key == keys.reference_key("host-1", "wav")

    services.store.put_raw(ref.reference_key, wav_bytes(1.0, freq=440.0), "audio/wav")
    with pytest.raises(ConsentError) as err:
        services.consent.verify("host-1")
    assert err.value.code == "consent_mismatch"

    services.consent.revoke("host-1")
    with pytest.raises(ConsentError) as err:
        services.consent.verify("host-1")
    assert err.value.code == "consent_revoked"


def test_revoke_deletes_the_reference_but_keeps_the_record(services):
    seed_speaker(services)
    record = services.consent.revoke("host-1")
    assert record.revoked_at is not None
    assert services.store.head(record.reference_key) is None
    assert services.consent.get("host-1").revoked_at is not None
    assert services.consent.list_speakers()[0].revoked is True


async def test_job_without_consent_is_refused_before_any_model_loads(client, services, tmp_path):
    source = seed_source(services, tmp_path)
    resp = await client.post("/jobs", json={**JOB, "source_key": source})
    assert resp.status_code == 409
    assert resp.json()["detail"].startswith("consent_required")
    assert services.adapters.total_loads() == 0
    assert services.manifests.read("demo-intro").status == "refused"


async def test_revoked_consent_refuses_a_rerun(client, services, tmp_path):
    seed_speaker(services)
    source = seed_source(services, tmp_path)
    assert (await client.post("/jobs", json={**JOB, "source_key": source})).status_code == 202
    loads = services.adapters.total_loads()
    services.consent.revoke("host-1")
    resp = await client.post("/jobs/demo-intro/run")
    assert resp.status_code == 409
    assert resp.json()["detail"].startswith("consent_revoked")
    assert services.adapters.total_loads() == loads
    assert services.manifests.read("demo-intro").status == "refused"


def test_voice_stage_reverifies_consent(services, tmp_path, monkeypatch):
    seed_speaker(services)
    source = seed_source(services, tmp_path)
    from app.types import CreateJobRequest

    services.jobs.create(CreateJobRequest(source_key=source, **JOB))
    services.consent.revoke("host-1")
    services.manifests.update("demo-intro", lambda m: [
        setattr(s, "status", "stale") for s in m.stages if s.stage in ("voice", "lipsync")])
    voice_loads = services.adapters.voice.loads
    with pytest.raises(ConsentError):
        services.pipeline.run("demo-intro")
    assert services.adapters.voice.loads == voice_loads
    assert services.manifests.read("demo-intro").status == "refused"
