"""Dubbing from the command line, over the same service layer as the API.

    python scripts/dub.py speaker-add --speaker-id host-1 --name "Host One" \
        --reference reference.wav --statement "I agree ..." --signed-by "Host One" \
        --signed-at 2026-11-26 --i-confirm-consent
    python scripts/dub.py upload --video-id demo-intro --file clip.mp4
    python scripts/dub.py run --video-id demo-intro --speaker-id host-1 --langs es,fr
    python scripts/dub.py resume --video-id demo-intro
    python scripts/dub.py rerender --video-id demo-intro --lang es
    python scripts/dub.py status --video-id demo-intro
    python scripts/dub.py links --video-id demo-intro --ttl 3600

Runs on the GPU host with no UI. Jobs run in this process (inline), so the
command returns when the job ends. Talks to the bucket in .env.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import sys
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(API_ROOT.parents[1] / ".env")

from app.repo import dubbing_keys as keys  # noqa: E402
from app.service.container import build_services  # noqa: E402
from app.service.errors import DubbingError  # noqa: E402
from app.types import CreateJobRequest, CreateSpeakerRequest  # noqa: E402
from app.types.dubbing import MUSETALK_MODEL, TBDUB_MODEL  # noqa: E402


def out(obj) -> None:
    data = obj.model_dump(mode="json") if hasattr(obj, "model_dump") else obj
    sys.stdout.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def _content_type(path: Path, allowed: dict[str, str]) -> tuple[str, str]:
    guessed = mimetypes.guess_type(path.name)[0] or ""
    if guessed == "audio/x-wav":
        guessed = "audio/wav"
    if guessed not in allowed:
        raise SystemExit(f"{path.name}: type {guessed or 'unknown'} not accepted "
                         f"({', '.join(sorted(allowed))})")
    return guessed, allowed[guessed]


def main() -> int:
    p = argparse.ArgumentParser(description="AI video dubbing CLI")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("speaker-add")
    s.add_argument("--speaker-id", required=True)
    s.add_argument("--name", required=True)
    s.add_argument("--reference", required=True, type=Path)
    s.add_argument("--statement", required=True)
    s.add_argument("--signed-by", required=True)
    s.add_argument("--signed-at", required=True)
    s.add_argument("--i-confirm-consent", action="store_true",
                   help="I am the speaker, or I hold the speaker's written consent")
    u = sub.add_parser("upload")
    u.add_argument("--video-id", required=True)
    u.add_argument("--file", required=True, type=Path)
    r = sub.add_parser("run")
    r.add_argument("--video-id", required=True)
    r.add_argument("--speaker-id", required=True)
    r.add_argument("--langs", default="es,fr")
    r.add_argument("--source-lang")
    r.add_argument("--translator", choices=["madlad400-3b-mt", "m2m100-1.2b"])
    r.add_argument("--lipsync-model", choices=[TBDUB_MODEL, MUSETALK_MODEL], default=TBDUB_MODEL)
    r.add_argument("--no-lip-sync", action="store_true")
    for name in ("resume", "status"):
        sub.add_parser(name).add_argument("--video-id", required=True)
    rr = sub.add_parser("rerender")
    rr.add_argument("--video-id", required=True)
    rr.add_argument("--lang", required=True)
    lk = sub.add_parser("links")
    lk.add_argument("--video-id", required=True)
    lk.add_argument("--ttl", type=int, default=None)
    args = p.parse_args()

    services = build_services(inline=True)
    try:
        if args.cmd == "speaker-add":
            if not args.i_confirm_consent:
                raise SystemExit("--i-confirm-consent is required")
            ct, ext = _content_type(args.reference, keys.REFERENCE_TYPES)
            key = keys.reference_key(args.speaker_id, ext)
            services.store.put_file(key, args.reference, ct)
            out(services.consent.create(CreateSpeakerRequest(
                speaker_id=args.speaker_id, display_name=args.name, reference_key=key,
                consent_statement=args.statement, signed_by=args.signed_by,
                signed_at=args.signed_at, confirm_consent=True)))
        elif args.cmd == "upload":
            ct, ext = _content_type(args.file, keys.SOURCE_TYPES)
            key = keys.source_key(args.video_id, ext)
            services.store.put_file(key, args.file, ct)
            out({"source_key": key})
        elif args.cmd == "run":
            source = next((h.key for h in services.store.list(keys.source_prefix(args.video_id))),
                          None)
            if source is None:
                raise SystemExit(f"no source uploaded for {args.video_id}; run `upload` first")
            out(services.jobs.create(CreateJobRequest(
                video_id=args.video_id, source_key=source, speaker_id=args.speaker_id,
                target_languages=[x.strip() for x in args.langs.split(",") if x.strip()],
                source_lang=args.source_lang, translator=args.translator,
                lip_sync=not args.no_lip_sync, lip_sync_model=args.lipsync_model)).manifest)
        elif args.cmd == "resume":
            out(services.jobs.run(args.video_id).manifest)
        elif args.cmd == "rerender":
            out(services.jobs.rerender(args.video_id, args.lang).manifest)
        elif args.cmd == "status":
            out(services.jobs.view(args.video_id).manifest)
        elif args.cmd == "links":
            out([link.model_dump(mode="json")
                 for link in services.jobs.review_links(args.video_id, args.ttl)])
    except DubbingError as e:
        sys.stderr.write(f"{e.detail}\n")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
