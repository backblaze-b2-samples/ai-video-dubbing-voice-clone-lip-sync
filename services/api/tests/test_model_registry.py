"""Every model is pinned, licensed from the allow-list, and from a known host."""

import re
from dataclasses import replace

import pytest

from app.config.models import (
    ALLOWED_LICENSES,
    MELO_LANGUAGE,
    REGISTRY,
    TARGET_LANGUAGES,
    TEXT_FRONTEND_EXTRA_LICENSES,
    TRANSLATORS,
    get_model,
    license_allowed,
)

SHA1 = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")


@pytest.mark.parametrize("spec", REGISTRY, ids=lambda s: s.id)
def test_every_entry_is_pinned(spec):
    assert spec.revision != "main"
    if spec.kind in ("hf", "git"):
        assert SHA1.fullmatch(spec.revision), f"{spec.id}: revision must be a 40-hex commit"
    else:
        assert spec.kind == "url"
        assert SHA256.fullmatch(spec.sha256), f"{spec.id}: url assets must pin a sha256"


@pytest.mark.parametrize("spec", REGISTRY, ids=lambda s: s.id)
def test_every_source_is_a_known_host(spec):
    if spec.kind == "hf":
        assert spec.source.startswith("https://huggingface.co/")
    elif spec.kind == "git":
        assert spec.source.startswith("https://github.com/")
    else:
        # The single exception: MediaPipe publishes the landmarker only at a
        # URL, so it is accepted only when pinned by SHA-256.
        assert spec.source.startswith("https://storage.googleapis.com/mediapipe-models/")
        assert spec.sha256


@pytest.mark.parametrize("spec", REGISTRY, ids=lambda s: s.id)
def test_every_license_is_allowed(spec):
    assert license_allowed(spec), f"{spec.id}: {spec.license} is not on the allow-list"


def test_cc_by_is_allowed_only_for_text_frontends():
    cc_by = [s for s in REGISTRY if s.license in TEXT_FRONTEND_EXTRA_LICENSES]
    assert [s.id for s in cc_by] == ["bert-es"]
    assert all(s.role == "text-frontend" for s in cc_by)
    as_model = replace(get_model("bert-es"), role="model")
    assert not license_allowed(as_model)
    assert "cc-by-4.0" not in ALLOWED_LICENSES


def test_excluded_models_are_absent():
    text = " ".join(f"{s.id} {s.repo}" for s in REGISTRY).lower()
    for name in ("nllb", "xtts", "wav2lip", "latentsync", "insightface", "face-parse", "79999"):
        assert name not in text


def test_language_matrix_is_covered():
    assert TARGET_LANGUAGES == ("en", "es", "fr", "zh", "ja", "ko")
    frontends = {s.language for s in REGISTRY if s.role == "text-frontend"}
    for lang in TARGET_LANGUAGES:
        assert get_model(f"melotts-{lang}").files == ("config.json", "checkpoint.pth")
        assert lang in MELO_LANGUAGE
        assert lang in frontends
    for translator in TRANSLATORS:
        assert get_model(translator).stage == "translate"


def test_ids_are_unique():
    ids = [s.id for s in REGISTRY]
    assert len(ids) == len(set(ids))
