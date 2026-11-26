"""B2 standards: custom user agent, endpoint from B2_REGION, explorer guard."""

import pytest

from app.config import settings
from app.repo import b2_client
from app.service import files as files_service

ATTRIBUTION = "b2ai-video-dubbing-language-variants"


def test_s3_client_carries_the_attribution_user_agent(monkeypatch):
    monkeypatch.setattr(settings, "b2_region", "eu-central-003")
    b2_client.get_s3_client.cache_clear()
    client = b2_client.get_s3_client()
    assert client.meta.config.user_agent_extra == ATTRIBUTION
    assert client.meta.endpoint_url == "https://s3.eu-central-003.backblazeb2.com"
    assert client.meta.config.signature_version == "s3v4"


def test_b2_env_names_are_the_standard_five():
    fields = set(type(settings).model_fields)
    for name in ("b2_application_key_id", "b2_application_key", "b2_bucket_name",
                 "b2_region", "b2_public_url_base"):
        assert name in fields


@pytest.mark.parametrize("key", [
    "dubbing/manifests/demo.json",
    "dubbing/variants/demo/es.mp4",
    "dubbing/consent/host-1/consent.json",
])
async def test_explorer_cannot_delete_managed_objects(client, monkeypatch, key):
    deleted = []
    monkeypatch.setattr(files_service, "delete_file", deleted.append)
    for resp in (await client.delete("/files-by-key", params={"key": key}),
                 await client.delete(f"/files/{key}")):
        assert resp.status_code == 409
        assert "managed by the dubbing app" in resp.json()["detail"]
    assert deleted == []


async def test_consent_guard_points_at_the_speakers_page(client):
    resp = await client.delete("/files-by-key",
                               params={"key": "dubbing/consent/host-1/reference.wav"})
    assert "Speakers page" in resp.json()["detail"]


async def test_explorer_still_deletes_other_objects(client, monkeypatch):
    deleted = []
    monkeypatch.setattr(files_service, "delete_file", deleted.append)
    resp = await client.delete("/files-by-key", params={"key": "other/notes.txt"})
    assert resp.status_code == 200
    assert deleted == ["other/notes.txt"]
