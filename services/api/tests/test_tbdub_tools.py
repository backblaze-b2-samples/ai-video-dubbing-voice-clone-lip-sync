"""Offline checks for setup and child process VRAM accounting."""

import sys

import pytest

from scripts import dub, gpu_preflight, setup_models


@pytest.mark.parametrize(("flags", "musetalk", "tbdub"), [
    ([], True, False),
    (["--lipsync-model", "tbdub-v1.1-student"], True, True),
    (["--skip-lipsync", "--lipsync-model", "tbdub-v1.1-student"], False, False),
])
def test_setup_dry_run_respects_model_selection(flags, musetalk, tbdub, monkeypatch, caplog):
    monkeypatch.setattr(sys, "argv", ["setup_models.py", "--dry-run", *flags])
    with caplog.at_level("INFO"):
        assert setup_models.main() == 0
    assert ("musetalk-code" in caplog.text) is musetalk
    assert ("tbdub-code" in caplog.text) is tbdub
    assert ("hubert-large-ll60k" in caplog.text) is tbdub
    assert ("mediapipe-face-landmarker" in caplog.text) is (musetalk or tbdub)


@pytest.mark.parametrize(("flags", "expected"), [
    ([], "tbdub-v1.1-student"),
    (["--lipsync-model", "musetalk-1.5"], "musetalk-1.5"),
])
def test_dub_cli_sends_selected_model(flags, expected, monkeypatch):
    from types import SimpleNamespace

    request = None

    def create(value):
        nonlocal request
        request = value
        return SimpleNamespace(manifest={})

    services = SimpleNamespace(
        store=SimpleNamespace(list=lambda _prefix: [SimpleNamespace(key="source.mp4")]),
        jobs=SimpleNamespace(create=create),
    )
    monkeypatch.setattr(dub, "build_services", lambda **_options: services)
    monkeypatch.setattr(sys, "argv", [
        "dub.py", "run", "--video-id", "demo", "--speaker-id", "host-1", *flags,
    ])
    assert dub.main() == 0
    assert request.lip_sync_model == expected


def test_vram_measurement_counts_only_child_on_all_gpus(monkeypatch):
    from types import SimpleNamespace

    def run(command, **_options):
        assert command == [
            "nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits",
        ]
        return SimpleNamespace(stdout="42, 1024\n99, 6000\n42, 512\n")
    monkeypatch.setattr(gpu_preflight.subprocess, "run", run)
    assert gpu_preflight.child_memory_gib(42) == 1.5
