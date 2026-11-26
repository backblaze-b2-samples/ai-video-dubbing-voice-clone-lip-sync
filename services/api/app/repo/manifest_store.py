"""Read and write `dubbing/manifests/<video-id>.json`.

Concurrency: read-modify-write runs under a per-video `threading.RLock`. The
single API process is the single writer (the job worker and the request
handlers share this store), which is documented in docs/RELIABILITY.md. Two
API processes against one bucket would need a conditional write instead.
"""

import json
from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from threading import Lock, RLock

from app.repo.dubbing_keys import manifest_key, manifests_prefix
from app.types import DubbingManifest


class ManifestStore:
    def __init__(self, store):
        self._store = store
        self._locks: dict[str, RLock] = defaultdict(RLock)
        self._guard = Lock()

    def lock(self, video_id: str) -> RLock:
        with self._guard:
            return self._locks[video_id]

    def read(self, video_id: str) -> DubbingManifest | None:
        try:
            raw = self._store.get_bytes(manifest_key(video_id))
        except FileNotFoundError:
            return None
        return DubbingManifest.model_validate_json(raw)

    def write(self, manifest: DubbingManifest) -> DubbingManifest:
        manifest.updated_at = datetime.now(UTC)
        body = json.dumps(manifest.model_dump(mode="json"), indent=2).encode()
        self._store.put_bytes(manifest_key(manifest.video_id), body, "application/json",
                              {"ai-dubbed": "true"})
        return manifest

    def update(self, video_id: str,
               mutate: Callable[[DubbingManifest], None]) -> DubbingManifest:
        with self.lock(video_id):
            manifest = self.read(video_id)
            if manifest is None:
                raise FileNotFoundError(manifest_key(video_id))
            mutate(manifest)
            return self.write(manifest)

    def list(self) -> list[DubbingManifest]:
        out: list[DubbingManifest] = []
        for head in self._store.list(manifests_prefix()):
            if not head.key.endswith(".json"):
                continue
            try:
                out.append(DubbingManifest.model_validate_json(self._store.get_bytes(head.key)))
            except (FileNotFoundError, ValueError):
                continue  # deleted mid-listing, or not one of ours
        return sorted(out, key=lambda m: m.updated_at, reverse=True)

    def delete(self, video_id: str) -> str:
        key = manifest_key(video_id)
        self._store.delete(key)
        return key
