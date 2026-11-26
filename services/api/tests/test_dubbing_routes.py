"""Route-level behavior of uploads, jobs, review links, catalog and delete."""

from app.repo import dubbing_keys as keys
from tests.fakes import seed_source, seed_speaker


async def test_source_upload_mints_the_key(client):
    resp = await client.post("/sources/upload", json={
        "video_id": "demo-intro", "filename": "../../Clip 1.mp4",
        "content_type": "video/mp4", "size_bytes": 1234})
    assert resp.status_code == 200
    body = resp.json()
    assert body["key"] == "dubbing/sources/demo-intro/source.mp4"
    assert body["headers"] == {"Content-Type": "video/mp4"}


async def test_source_upload_rejects_bad_type_and_id(client):
    resp = await client.post("/sources/upload", json={
        "video_id": "demo", "filename": "a.txt", "content_type": "text/plain", "size_bytes": 3})
    assert resp.status_code == 415
    resp = await client.post("/sources/upload", json={
        "video_id": "Bad ID", "filename": "a.mp4", "content_type": "video/mp4", "size_bytes": 3})
    assert resp.status_code == 422


async def test_reference_upload_refuses_an_existing_speaker(client, services):
    seed_speaker(services)
    resp = await client.post("/speakers/reference-upload", json={
        "speaker_id": "host-1", "filename": "r.wav", "content_type": "audio/wav",
        "size_bytes": 100})
    assert resp.status_code == 409


async def test_job_requires_an_uploaded_source(client, services):
    seed_speaker(services)
    resp = await client.post("/jobs", json={
        "video_id": "demo-intro", "source_key": keys.source_key("demo-intro", "mp4"),
        "speaker_id": "host-1", "target_languages": ["es"]})
    assert resp.status_code == 404
    assert resp.json()["detail"].startswith("upload_missing")


async def test_job_rejects_unsupported_language(client, services, tmp_path):
    seed_speaker(services)
    source = seed_source(services, tmp_path)
    resp = await client.post("/jobs", json={
        "video_id": "demo-intro", "source_key": source, "speaker_id": "host-1",
        "target_languages": ["xx"]})
    assert resp.status_code == 400


async def test_list_view_links_and_delete(client, services, tmp_path):
    seed_speaker(services)
    source = seed_source(services, tmp_path)
    resp = await client.post("/jobs", json={
        "video_id": "demo-intro", "source_key": source, "speaker_id": "host-1",
        "target_languages": ["es", "fr"], "translator": "m2m100-1.2b"})
    assert resp.status_code == 202
    jobs = (await client.get("/jobs")).json()
    assert jobs[0]["video_id"] == "demo-intro"
    assert jobs[0]["stages_done"] == jobs[0]["stages_total"] == 8
    view = (await client.get("/jobs/demo-intro")).json()
    assert view["speech_text"]["segments"][0]["text"] == "Hello there."
    assert view["manifest"]["translator"] == "m2m100-1.2b"

    links = (await client.post("/jobs/demo-intro/review-links",
                               json={"expires_in_seconds": 10**9})).json()
    assert [link["language"] for link in links] == ["es", "fr"]
    assert all(link["ai_label"] == "AI-dubbed" for link in links)
    assert all("X-Amz-Expires=604800" in link["url"] for link in links)

    resp = await client.delete("/jobs/demo-intro")
    assert resp.status_code == 200
    deleted = resp.json()["deleted_keys"]
    assert keys.manifest_key("demo-intro") in deleted
    assert not any("/consent/" in k for k in deleted)
    assert services.store.head(keys.consent_key("host-1")) is not None
    assert not [k for k in services.store.objects if "demo-intro" in k]


async def test_review_links_without_variants_is_404(client, services, tmp_path):
    resp = await client.post("/jobs/nothing-here/review-links", json={})
    assert resp.status_code == 404


async def test_model_catalog(client):
    body = (await client.get("/models")).json()
    assert body["languages"] == ["en", "es", "fr", "zh", "ja", "ko"]
    assert body["device"] == "cpu"
    assert body["lipsync_available"] is False
    ids = {m["id"] for m in body["stages"]}
    assert {"whisper-large-v3-turbo", "madlad400-3b-mt", "openvoice-v2", "musetalk-1.5"} <= ids
    assert all(not m["loaded"] for m in body["stages"])
