"""Direct-to-B2 upload helpers shared by the source and reference flows.

The API mints every key (the browser never chooses where bytes land), signs
size and content type into a presigned PUT, and afterwards inspects the stored
object with a HEAD plus a magic-byte sniff of its first bytes.
"""

from collections.abc import Callable

from app.config import settings
from app.repo import invalidate_listing
from app.service.errors import DubbingError, NotFoundError, TooLargeError, UnsupportedTypeError
from app.types import PresignUploadResponse
from app.types.formatting import humanize_bytes

_SIGNATURES: dict[str, Callable[[bytes], bool]] = {
    "video/mp4": lambda d: d[4:8] == b"ftyp",
    "video/quicktime": lambda d: d[4:8] in (b"ftyp", b"moov", b"mdat", b"wide", b"free"),
    "video/webm": lambda d: d[:4] == b"\x1a\x45\xdf\xa3",
    "audio/wav": lambda d: d[:4] == b"RIFF" and d[8:12] == b"WAVE",
    "audio/x-wav": lambda d: d[:4] == b"RIFF" and d[8:12] == b"WAVE",
    "audio/mpeg": lambda d: d[:3] == b"ID3" or (len(d) >= 2 and d[0] == 0xFF and (d[1] & 0xE0) == 0xE0),
    "audio/mp4": lambda d: d[4:8] == b"ftyp",
    "audio/x-m4a": lambda d: d[4:8] == b"ftyp",
}
SNIFF_BYTES = 64


def matches_content_signature(data: bytes, content_type: str) -> bool:
    """True if the leading bytes fit `content_type` (unknown types pass)."""
    check = _SIGNATURES.get(content_type)
    return check(data) if check else True


def validate_declared(content_type: str, size_bytes: int, allowed: dict[str, str],
                      max_bytes: int) -> str:
    """Check a declared upload and return the extension for its key."""
    if size_bytes <= 0:
        raise DubbingError("empty file", code="empty_file")
    if size_bytes > max_bytes:
        raise TooLargeError(f"file too large; max {humanize_bytes(max_bytes)}")
    ext = allowed.get(content_type)
    if ext is None:
        raise UnsupportedTypeError(
            f"type {content_type!r} not accepted; use one of {', '.join(sorted(allowed))}"
        )
    return ext


def presign_put(store, key: str, content_type: str, size_bytes: int) -> PresignUploadResponse:
    expires_in = settings.presign_upload_expiry_seconds
    url = store.presign_put(key, content_type, size_bytes, expires_in)
    return PresignUploadResponse(
        key=key, url=url, method="PUT", content_type=content_type,
        headers={"Content-Type": content_type}, expires_in=expires_in,
    )


def verify_stored(store, key: str, allowed: dict[str, str], max_bytes: int):
    """HEAD + sniff an object the browser uploaded. Returns its ObjectHead."""
    head = store.head(key)
    if head is None:
        raise NotFoundError(f"uploaded object {key} not found; upload it first",
                            code="upload_missing")
    if head.size <= 0:
        raise DubbingError("uploaded object is empty", code="empty_file")
    if head.size > max_bytes:
        raise TooLargeError(f"uploaded object is over {humanize_bytes(max_bytes)}")
    if head.content_type not in allowed:
        raise UnsupportedTypeError(f"uploaded object has type {head.content_type!r}")
    data = store.head_bytes(key, SNIFF_BYTES)
    if data is not None and not matches_content_signature(data, head.content_type):
        raise UnsupportedTypeError("file contents do not match the declared type")
    invalidate_listing()
    return head

