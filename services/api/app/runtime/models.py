"""Model catalog: pinned revisions, licenses, device and lip-sync availability."""

from fastapi import APIRouter

from app.service.container import get_services
from app.types import ModelCatalog

router = APIRouter()


@router.get("/models", response_model=ModelCatalog)
def model_catalog():
    return get_services().catalog()
