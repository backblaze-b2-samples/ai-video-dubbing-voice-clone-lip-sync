"""Key layout for everything this app writes. Pure functions, no I/O.

    dubbing/sources/<video-id>/source.<ext>
    dubbing/consent/<speaker-id>/reference.<wav|mp3|m4a>
    dubbing/consent/<speaker-id>/consent.json
    dubbing/jobs/<video-id>/source-audio.wav
    dubbing/jobs/<video-id>/speech-text.json
    dubbing/jobs/<video-id>/<lang>/translation.json
    dubbing/jobs/<video-id>/<lang>/audio.wav
    dubbing/variants/<video-id>/<lang>.mp4
    dubbing/manifests/<video-id>.json
"""

import re

from app.config.models import TARGET_LANGUAGES

PREFIX = "dubbing/"
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")

SOURCE_TYPES = {"video/mp4": "mp4", "video/quicktime": "mov", "video/webm": "webm"}
REFERENCE_TYPES = {"audio/wav": "wav", "audio/x-wav": "wav", "audio/mpeg": "mp3",
                   "audio/mp4": "m4a", "audio/x-m4a": "m4a"}


class InvalidIdError(ValueError):
    """An id or language that cannot form a key."""


def validate_slug(value: str, what: str = "id") -> str:
    if not isinstance(value, str) or not _SLUG.fullmatch(value):
        raise InvalidIdError(f"{what} must match ^[a-z0-9][a-z0-9-]{{0,62}}$")
    return value


def validate_language(lang: str) -> str:
    if lang not in TARGET_LANGUAGES:
        raise InvalidIdError(f"unsupported language {lang!r}; supported: {', '.join(TARGET_LANGUAGES)}")
    return lang


def is_managed(key: str) -> bool:
    return key.startswith(PREFIX)


def source_key(video_id: str, ext: str) -> str:
    return f"{PREFIX}sources/{validate_slug(video_id, 'video_id')}/source.{ext}"


def source_prefix(video_id: str) -> str:
    return f"{PREFIX}sources/{validate_slug(video_id, 'video_id')}/"


def consent_prefix(speaker_id: str) -> str:
    return f"{PREFIX}consent/{validate_slug(speaker_id, 'speaker_id')}/"


def consent_key(speaker_id: str) -> str:
    return f"{consent_prefix(speaker_id)}consent.json"


def reference_key(speaker_id: str, ext: str) -> str:
    return f"{consent_prefix(speaker_id)}reference.{ext}"


def job_prefix(video_id: str) -> str:
    return f"{PREFIX}jobs/{validate_slug(video_id, 'video_id')}/"


def source_audio_key(video_id: str) -> str:
    return f"{job_prefix(video_id)}source-audio.wav"


def speech_text_key(video_id: str) -> str:
    return f"{job_prefix(video_id)}speech-text.json"


def translation_key(video_id: str, lang: str) -> str:
    return f"{job_prefix(video_id)}{validate_language(lang)}/translation.json"


def audio_key(video_id: str, lang: str) -> str:
    return f"{job_prefix(video_id)}{validate_language(lang)}/audio.wav"


def variants_prefix(video_id: str | None = None) -> str:
    if video_id is None:
        return f"{PREFIX}variants/"
    return f"{PREFIX}variants/{validate_slug(video_id, 'video_id')}/"


def variant_key(video_id: str, lang: str) -> str:
    return f"{variants_prefix(video_id)}{validate_language(lang)}.mp4"


def manifests_prefix() -> str:
    return f"{PREFIX}manifests/"


def manifest_key(video_id: str) -> str:
    return f"{manifests_prefix()}{validate_slug(video_id, 'video_id')}.json"


def consents_prefix() -> str:
    return f"{PREFIX}consent/"


def job_object_prefixes(video_id: str) -> list[str]:
    """Everything a job owns (its consent record is NOT included)."""
    return [source_prefix(video_id), job_prefix(video_id), variants_prefix(video_id)]


def parse_variant_key(key: str) -> tuple[str, str] | None:
    """`dubbing/variants/<video-id>/<lang>.mp4` -> (video_id, lang)."""
    m = re.fullmatch(rf"{re.escape(PREFIX)}variants/([a-z0-9][a-z0-9-]{{0,62}})/([a-z]{{2}})\.mp4", key)
    return (m.group(1), m.group(2)) if m else None
