"""Source video uploads: presign under `dubbing/sources/<video-id>/` and verify."""

from app.config import settings
from app.repo import dubbing_keys as keys
from app.service.errors import ConflictError, DubbingError
from app.service.upload import presign_put, validate_declared, verify_stored
from app.types import PresignUploadResponse, SourceUploadRequest


class SourceService:
    def __init__(self, store, manifests):
        self._store = store
        self._manifests = manifests

    def presign_source(self, req: SourceUploadRequest) -> PresignUploadResponse:
        ext = validate_declared(req.content_type, req.size_bytes, keys.SOURCE_TYPES,
                                settings.max_source_bytes)
        if self._manifests.read(req.video_id) is not None:
            raise ConflictError(f"a job for {req.video_id} already exists; pick a new video id",
                                code="job_exists")
        return presign_put(self._store, keys.source_key(req.video_id, ext), req.content_type,
                           req.size_bytes)

    def verify_source(self, video_id: str, source_key: str):
        ext = source_key.rsplit(".", 1)[-1]
        if source_key != keys.source_key(video_id, ext) or ext not in set(
            keys.SOURCE_TYPES.values()
        ):
            raise DubbingError(f"source_key must be {keys.source_prefix(video_id)}source.<ext>",
                               code="bad_source_key")
        return verify_stored(self._store, source_key, keys.SOURCE_TYPES,
                             settings.max_source_bytes)
