"""Mirror guard, sha256-pinned assets, device selection, lip-sync availability."""

import sys

import pytest

from app.config.models import get_model
from app.repo import device, model_cache
from app.repo.asr_whisper import WhisperASR
from app.repo.lipsync_musetalk import lipsync_available
from app.repo.model_cache import ModelSourceError, check_hf_endpoint


@pytest.mark.parametrize("value", ["", "https://huggingface.co", "https://huggingface.co/"])
def test_official_endpoint_is_accepted(value):
    check_hf_endpoint(value)


@pytest.mark.parametrize("value", ["https://hf-mirror.com", "http://huggingface.co.evil"])
def test_mirrors_are_refused(value):
    with pytest.raises(ModelSourceError, match="HF_ENDPOINT"):
        check_hf_endpoint(value)


def test_adapter_refuses_a_mirror_before_importing_transformers(monkeypatch):
    monkeypatch.setenv("HF_ENDPOINT", "https://hf-mirror.com")
    monkeypatch.setitem(sys.modules, "transformers", None)  # any import would fail loudly
    asr = WhisperASR("cpu")
    with pytest.raises(ModelSourceError):
        asr.load()
    assert asr.loads == 0


def test_url_asset_rejects_a_wrong_checksum(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HOME", str(tmp_path))
    spec = get_model("mediapipe-face-landmarker")
    target = model_cache.assets_dir() / spec.id / spec.files[0]
    target.parent.mkdir(parents=True)
    target.write_bytes(b"not the landmarker")
    with pytest.raises(ModelSourceError, match="sha256"):
        model_cache.url_asset(spec, download=False)
    assert not target.exists()


def test_url_asset_requires_setup_when_missing(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HOME", str(tmp_path))
    with pytest.raises(FileNotFoundError, match="models:setup"):
        model_cache.url_asset(get_model("mediapipe-face-landmarker"), download=False)


def test_device_falls_back_to_cpu_without_torch(monkeypatch):
    monkeypatch.setitem(sys.modules, "torch", None)
    assert device.resolve_device("auto") == "cpu"
    assert device.resolve_device("cuda") == "cpu"
    assert device.resolve_device("mps") == "cpu"
    assert device.peak_memory_gib() is None
    with pytest.raises(ValueError):
        device.resolve_device("tpu")


def test_lipsync_needs_cuda_or_mps_unless_forced():
    assert lipsync_available("cuda", False)
    assert lipsync_available("mps", False)
    assert not lipsync_available("cpu", False)
    assert lipsync_available("cpu", True)


def test_missing_model_stack_explains_how_to_install(monkeypatch):
    from app.repo.model_cache import ModelStackMissing, import_or_explain
    from app.repo.translate_m2m100 import M2M100Translator

    monkeypatch.setitem(sys.modules, "transformers", None)
    with pytest.raises(ModelStackMissing, match=r"requirements-model\.txt"):
        import_or_explain("transformers")
    with pytest.raises(ModelStackMissing):
        M2M100Translator("cpu").load()
