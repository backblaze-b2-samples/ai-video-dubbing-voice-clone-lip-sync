from pydantic import Field

from app.types.base import ResponseModel


class PresignUploadResponse(ResponseModel):
    """A short-lived presigned PUT the browser uploads to, plus the exact
    headers it must send. `Content-Length` and `content-type` are signed into
    the URL, so B2 rejects a body of any other size or type.
    """

    key: str
    url: str
    method: str
    content_type: str
    headers: dict[str, str] = Field(
        description=(
            "Signed into the URL, so the browser must send them verbatim — B2 "
            "answers a mismatch with 403."
        )
    )
    expires_in: int
