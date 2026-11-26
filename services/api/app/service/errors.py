"""Service errors carry an HTTP status and a stable machine code.

Routers turn them into `HTTPException(status, detail="<code>: <message>")`, so
the frontend's `body.detail` string still reads naturally while scripts and
tests can match the code prefix (e.g. `consent_required`).
"""


class DubbingError(Exception):
    status = 400
    code = "bad_request"

    def __init__(self, message: str, *, code: str | None = None, status: int | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        if status:
            self.status = status

    @property
    def detail(self) -> str:
        return f"{self.code}: {self.message}"


class NotFoundError(DubbingError):
    status = 404
    code = "not_found"


class ConflictError(DubbingError):
    status = 409
    code = "conflict"


class ConsentError(ConflictError):
    """`consent_required`, `consent_revoked` or `consent_mismatch`."""

    code = "consent_required"


class TooLargeError(DubbingError):
    status = 413
    code = "too_large"


class UnsupportedTypeError(DubbingError):
    status = 415
    code = "unsupported_type"
