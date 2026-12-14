"""Process-wide wiring: one store, one manifest store, one worker queue.

Built lazily on first use so importing the app (tests, OpenAPI export) never
touches B2 or probes for a GPU. Tests swap in fakes with `set_services()`.
"""

from dataclasses import dataclass
from threading import Lock

from app.config import settings
from app.config.models import REGISTRY, TARGET_LANGUAGES
from app.repo.dubbing_store import B2DubbingStore
from app.repo.manifest_store import ManifestStore
from app.service.adapters import ModelAdapters, default_adapters
from app.service.consent import ConsentService
from app.service.job_queue import JobQueue
from app.service.jobs import JobService
from app.service.pipeline import DubbingPipeline
from app.service.sources import SourceService
from app.types import ModelCatalog, ModelInfo
from app.types.dubbing import MUSETALK_MODEL, TBDUB_MODEL
from app.types.speakers import LipSyncModelInfo


@dataclass
class Services:
    store: object
    manifests: ManifestStore
    consent: ConsentService
    sources: SourceService
    adapters: ModelAdapters
    pipeline: DubbingPipeline
    queue: JobQueue
    jobs: JobService

    def catalog(self) -> ModelCatalog:
        loaded = self.adapters.loaded_ids()
        lip_sync_models = []
        for model_id in (TBDUB_MODEL, MUSETALK_MODEL):
            reason = self.adapters.lipsync_unavailable_reason(model_id)
            lip_sync_models.append(LipSyncModelInfo(
                id=model_id, available=reason is None, reason=reason,
            ))
        return ModelCatalog(
            stages=[ModelInfo(id=s.id, stage=s.stage, role=s.role, source=s.source,
                              revision=s.revision or s.sha256, license=s.license,
                              language=s.language, loaded=s.id in loaded) for s in REGISTRY],
            languages=list(TARGET_LANGUAGES), translator=settings.translator,
            device=self.adapters.device, lipsync_available=self.adapters.lipsync_available,
            default_lip_sync_model=TBDUB_MODEL, lip_sync_models=lip_sync_models,
            review_link_ttl_seconds=settings.review_link_ttl_seconds,
        )


def build_services(store=None, adapters: ModelAdapters | None = None, inline: bool = False,
                   work_root=None) -> Services:
    store = store or B2DubbingStore()
    adapters = adapters or default_adapters()
    manifests = ManifestStore(store)
    consent = ConsentService(store)
    sources = SourceService(store, manifests)
    pipeline = DubbingPipeline(store, manifests, consent, adapters, work_root)
    job_queue = JobQueue(lambda vid, langs, progress: pipeline.run(vid, langs, progress),
                         inline=inline)
    jobs = JobService(store, manifests, consent, sources, job_queue)
    return Services(store, manifests, consent, sources, adapters, pipeline, job_queue, jobs)


_services: Services | None = None
_lock = Lock()


def get_services() -> Services:
    global _services
    with _lock:
        if _services is None:
            _services = build_services()
        return _services


def set_services(services: Services | None) -> None:
    global _services
    with _lock:
        _services = services
