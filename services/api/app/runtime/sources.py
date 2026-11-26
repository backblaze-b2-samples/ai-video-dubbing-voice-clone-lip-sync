"""Source video upload (presigned PUT under dubbing/sources/<video-id>/)."""

from fastapi import APIRouter

from app.runtime.http_errors import service_errors
from app.service.container import get_services
from app.types import PresignUploadResponse, SourceUploadRequest

router = APIRouter()


@router.post("/sources/upload", response_model=PresignUploadResponse)
def presign_source(req: SourceUploadRequest):
    """The browser PUTs the source straight to B2; `POST /jobs` verifies it."""
    with service_errors():
        return get_services().sources.presign_source(req)
