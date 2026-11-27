"""In-process FIFO with ONE worker thread: one GPU job at a time.

Live status (current stage, progress, error) is kept in memory only; the
manifest in B2 is the durable record. A restart loses the queue but not the
work: re-running a job resumes from its last finished stage.
"""

import logging
import queue
import threading
from collections.abc import Callable

from app.service.errors import ConflictError
from app.types import LiveStatus

logger = logging.getLogger(__name__)

Runner = Callable[[str, list[str] | None, Callable], None]


class JobQueue:
    def __init__(self, runner: Runner, inline: bool = False):
        self._runner = runner
        self._inline = inline  # tests: run on the caller's thread
        self._queue: queue.Queue[tuple[str, list[str] | None]] = queue.Queue()
        self._live: dict[str, LiveStatus] = {}
        self._lock = threading.Lock()
        self._worker: threading.Thread | None = None

    def live(self, video_id: str) -> LiveStatus:
        with self._lock:
            return self._live.get(video_id, LiveStatus(state="idle", progress=0.0)).model_copy()

    def is_busy(self, video_id: str) -> bool:
        return self.live(video_id).state in ("queued", "running")

    def enqueue(self, video_id: str, languages: list[str] | None = None) -> None:
        with self._lock:
            current = self._live.get(video_id)
            if current and current.state in ("queued", "running"):
                raise ConflictError(f"job {video_id} is already {current.state}",
                                    code="job_running")
            self._live[video_id] = LiveStatus(state="queued", progress=0.0)
        if self._inline:
            self._execute(video_id, languages)
            return
        self._queue.put((video_id, languages))
        self._ensure_worker()

    def _ensure_worker(self) -> None:
        with self._lock:
            if self._worker is None or not self._worker.is_alive():
                self._worker = threading.Thread(target=self._loop, name="dubbing-worker",
                                                daemon=True)
                self._worker.start()

    def _loop(self) -> None:
        while True:
            video_id, languages = self._queue.get()
            try:
                self._execute(video_id, languages)
            finally:
                self._queue.task_done()

    def _progress(self, video_id: str):
        def report(stage: str | None, language: str | None, fraction: float,
                   stage_fraction: float | None = None, detail: str | None = None) -> None:
            with self._lock:
                self._live[video_id] = LiveStatus(
                    state="running", current_stage=stage, current_language=language,
                    progress=round(fraction, 3),
                    stage_progress=None if stage_fraction is None else round(stage_fraction, 3),
                    stage_detail=detail,
                )
        return report

    def _execute(self, video_id: str, languages: list[str] | None) -> None:
        self._progress(video_id)(None, None, 0.0)
        error: str | None = None
        try:
            self._runner(video_id, languages, self._progress(video_id))
        except Exception as e:
            error = getattr(e, "detail", None) or str(e) or type(e).__name__
            logger.warning("Job %s ended with an error: %s", video_id, error)
        with self._lock:
            self._live[video_id] = LiveStatus(state="idle", progress=1.0 if not error else 0.0,
                                              error=error)

    def wait_idle(self, timeout: float = 30.0) -> None:
        """Block until queued work is done (scripts and tests)."""
        done = threading.Event()

        def waiter():
            self._queue.join()
            done.set()

        threading.Thread(target=waiter, daemon=True).start()
        done.wait(timeout)
