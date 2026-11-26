"""Editing one language marks only it stale; re-rendering it leaves others untouched."""

from app.repo import dubbing_keys as keys
from app.service.pipeline import find_record
from app.types import CreateJobRequest, TranslationDoc
from tests.fakes import seed_source, seed_speaker


def _run(services, tmp_path):
    seed_speaker(services)
    source = seed_source(services, tmp_path)
    return services.jobs.create(CreateJobRequest(
        video_id="demo-intro", source_key=source, speaker_id="host-1",
        target_languages=["es", "fr"]))


async def test_edit_marks_that_language_stale(client, services, tmp_path):
    _run(services, tmp_path)
    resp = await client.put("/jobs/demo-intro/languages/es/translation",
                            json={"segments": [{"index": 0, "text": "Hola a todos."}]})
    assert resp.status_code == 200
    m = resp.json()["manifest"]
    status = {(s["stage"], s["language"]): s["status"] for s in m["stages"]}
    assert status[("voice", "es")] == "stale" and status[("lipsync", "es")] == "stale"
    assert status[("voice", "fr")] == "done" and status[("lipsync", "fr")] == "done"
    doc = TranslationDoc.model_validate_json(
        services.store.get_bytes(keys.translation_key("demo-intro", "es")))
    assert doc.edited is True and doc.segments[0].text == "Hola a todos."
    assert resp.json()["translations"]["es"]["segments"][0]["text"] == "Hola a todos."


async def test_edit_rejects_unknown_segment(client, services, tmp_path):
    _run(services, tmp_path)
    resp = await client.put("/jobs/demo-intro/languages/es/translation",
                            json={"segments": [{"index": 99, "text": "x"}]})
    assert resp.status_code == 400
    assert resp.json()["detail"].startswith("bad_segment")


async def test_rerender_touches_only_the_edited_language(client, services, tmp_path):
    m = _run(services, tmp_path).manifest
    fr_before = {s.stage: (s.sha256, s.finished_at) for s in m.stages if s.language == "fr"}
    es_variant_before = next(v.sha256 for v in m.variants if v.language == "es")
    await client.put("/jobs/demo-intro/languages/es/translation",
                     json={"segments": [{"index": 1, "text": "Bienvenidos a la demo."}]})
    spoken_before = len(services.adapters.voice.spoken)
    resp = await client.post("/jobs/demo-intro/languages/es/rerender")
    assert resp.status_code == 202
    m = services.manifests.read("demo-intro")
    assert m.status == "succeeded"
    fr_after = {s.stage: (s.sha256, s.finished_at) for s in m.stages if s.language == "fr"}
    assert fr_after == fr_before
    es_variant_after = next(v.sha256 for v in m.variants if v.language == "es")
    assert es_variant_after != es_variant_before
    new_lines = services.adapters.voice.spoken[spoken_before:]
    assert {lang for lang, _ in new_lines} == {"es"}
    assert ("es", "Bienvenidos a la demo.") in new_lines
    assert find_record(m, "translate", "es").status == "done"


async def test_rerender_unknown_language_is_404(client, services, tmp_path):
    _run(services, tmp_path)
    resp = await client.post("/jobs/demo-intro/languages/ja/rerender")
    assert resp.status_code == 404
