"""Map service errors to HTTP responses, in one place for every dubbing router."""

import contextlib

from fastapi import HTTPException

from app.repo.dubbing_keys import InvalidIdError
from app.repo.dubbing_store import StoreError
from app.service.errors import DubbingError


@contextlib.contextmanager
def service_errors():
    try:
        yield
    except DubbingError as e:
        raise HTTPException(status_code=e.status, detail=e.detail) from None
    except InvalidIdError as e:
        raise HTTPException(status_code=400, detail=f"bad_id: {e}") from None
    except StoreError as e:
        raise HTTPException(status_code=502, detail=f"storage_error: {e}") from None
