"""Measure peak GPU memory and time per stage on a short clip, locally (no B2).

    pnpm gpu:preflight -- --clip clip.mp4 --reference reference.wav --lang es

Runs the real adapters stage by stage, one model family at a time, exactly as
the pipeline does: transcribe, translate, voice, lip sync. Records
torch.cuda.max_memory_allocated() per stage and exits non-zero if any stage
peaks above --limit-gib (default 24). Prints a Markdown table for the
"Results on the reference GPU" section of docs/verification.md. The clip and reference are supplied by the operator
(DUBBING_TEST_SOURCE / DUBBING_TEST_REFERENCE); the repository ships no media.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(API_ROOT.parents[1] / ".env")

from app.config import settings  # noqa: E402
from app.repo import device as device_mod  # noqa: E402
from app.repo import media_ffmpeg as media  # noqa: E402
from app.service.adapters import default_adapters  # noqa: E402
from app.service.stages import ai_tags  # noqa: E402


def measure(rows: list, stage: str, fn):
    device_mod.reset_peak_memory()
    t0 = time.monotonic()
    result = fn()
    peak = device_mod.peak_memory_gib()
    rows.append((stage, peak, time.monotonic() - t0))
    return result


def main() -> int:
    p = argparse.ArgumentParser(description="GPU preflight: peak VRAM per stage")
    p.add_argument("--clip", default=os.environ.get("DUBBING_TEST_SOURCE"))
    p.add_argument("--reference", default=os.environ.get("DUBBING_TEST_REFERENCE"))
    p.add_argument("--lang", default="es")
    p.add_argument("--translator", default=settings.translator)
    p.add_argument("--limit-gib", type=float, default=24.0)
    args = p.parse_args()
    if not args.clip or not args.reference:
        p.error("--clip and --reference (or DUBBING_TEST_SOURCE / DUBBING_TEST_REFERENCE)")

    a = default_adapters()
    work = Path(tempfile.mkdtemp(prefix="dub-preflight-"))
    rows: list[tuple[str, float | None, float]] = []
    try:
        info = media.probe(args.clip)
        wav = media.extract_audio(args.clip, work / "source.wav")
        lang, segs = measure(rows, "transcribe", lambda: a.asr.transcribe(str(wav)))
        a.asr.unload()
        translator = a.translators[args.translator]
        texts = measure(rows, f"translate ({args.translator})",
                        lambda: translator.translate([s[2] for s in segs], lang, args.lang))
        translator.unload()

        def voice():
            tone = a.voice.prepare(Path(args.reference), "preflight-reference", work)
            fitted = []
            for i, ((start, _end, _), text) in enumerate(zip(segs, texts, strict=True)):
                nxt = segs[i + 1][0] if i + 1 < len(segs) else info.duration_s
                raw = a.voice.speak(text, args.lang, tone, work / f"raw{i}.wav", work)
                out = work / f"fit{i}.wav"
                media.time_fit(media.to_wav(raw, work / f"n{i}.wav"), max(0.2, nxt - start), out)
                fitted.append((start, out))
            return media.assemble_track(fitted, info.duration_s, work / "track.wav")

        track = measure(rows, "voice (MeloTTS + OpenVoice V2)", voice)
        a.voice.unload()
        if a.lipsync_available:
            fps = measure(rows, "lip sync (MuseTalk 1.5)",
                          lambda: a.lipsync.render(Path(args.clip), track, work / "frames", work))
            media.encode_frames(work / "frames", fps, track, work / "out.mp4",
                                ai_tags("preflight", args.lang))
            a.lipsync.unload()
        else:
            rows.append(("lip sync (MuseTalk 1.5)", None, 0.0))
    finally:
        shutil.rmtree(work, ignore_errors=True)

    sys.stdout.write(f"\nDevice: {a.device}; clip {info.duration_s:.1f} s; target {args.lang}\n\n")
    sys.stdout.write("| Stage | Peak VRAM (GiB) | Seconds |\n|---|---|---|\n")
    over = False
    for stage, peak, secs in rows:
        shown = "n/a" if peak is None else f"{peak:.2f}"
        over = over or (peak is not None and peak > args.limit_gib)
        sys.stdout.write(f"| {stage} | {shown} | {secs:.1f} |\n")
    if over:
        sys.stderr.write(f"FAIL: a stage peaked above {args.limit_gib} GiB\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
