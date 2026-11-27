"""Stage runner: resume, one model family at a time, manifest after every stage.

Order is stage-major (extract, transcribe, every translate, every voice, every
lipsync), so each model family is loaded once and released before the next:
peak memory is the largest single stage, not the sum.

Resume rule: a stage is skipped when its record says `done` AND `head_object`
on its `output_key` returns the recorded `sha256` metadata. Anything else runs
again. The manifest is written after every stage, so a killed process resumes
from the last finished stage.
"""

import logging
import shutil
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from app.config import settings
from app.service import stages
from app.service.errors import ConsentError
from app.types import DubbingManifest, StageRecord

logger = logging.getLogger(__name__)

FAMILIES = ("extract", "transcribe", "translate", "voice", "lipsync")
# (stage, language, job fraction[, stage fraction, detail]); see JobQueue._progress
Progress = Callable[..., None]


class StopRequested(Exception):
    """The DUBBING_STOP_AFTER test hook ended the run on purpose."""


def find_record(m: DubbingManifest, stage: str, language: str | None) -> StageRecord:
    for record in m.stages:
        if record.stage == stage and record.language == language:
            return record
    record = StageRecord(stage=stage, language=language)
    m.stages.append(record)
    return record


def initial_stages(languages: list[str]) -> list[StageRecord]:
    records = [StageRecord(stage="extract"), StageRecord(stage="transcribe")]
    for family in ("translate", "voice", "lipsync"):
        records += [StageRecord(stage=family, language=lang) for lang in languages]
    return records


class DubbingPipeline:
    def __init__(self, store, manifests, consent, adapters, work_root: Path | None = None):
        self.store = store
        self.manifests = manifests
        self.consent = consent
        self.adapters = adapters
        self.work_root = Path(work_root or settings.dubbing_work_dir)

    def is_done(self, record: StageRecord) -> bool:
        if record.status != "done" or not record.output_key or not record.sha256:
            return False
        head = self.store.head(record.output_key)
        return head is not None and head.metadata.get("sha256") == record.sha256

    def run(self, video_id: str, languages: list[str] | None = None,
            progress: Progress | None = None) -> DubbingManifest:
        m = self.manifests.read(video_id)
        if m is None:
            raise FileNotFoundError(video_id)
        langs = [lang for lang in (languages or m.target_languages) if lang in m.target_languages]
        work = self.work_root / video_id
        work.mkdir(parents=True, exist_ok=True)
        ctx = stages.StageContext(pipeline=self, work=work)
        plan = [("extract", None), ("transcribe", None)]
        plan += [(fam, lang) for fam in ("translate", "voice", "lipsync") for lang in langs]
        self._set_status(m, "running", error=None)
        failed_langs: set[str] = set()
        try:
            for i, (family, lang) in enumerate(plan):
                if lang in failed_langs:
                    continue
                if progress:
                    progress(family, lang, i / len(plan))
                ctx.report = self._stage_reporter(progress, family, lang, i, len(plan))
                ok = self._run_stage(m, ctx, family, lang)
                if not ok and lang is None:
                    raise RuntimeError(find_record(m, family, None).error or f"{family} failed")
                if not ok:
                    failed_langs.add(lang)
                if self._family_finished(plan, i, family):
                    self._release(family)
                    if settings.dubbing_stop_after == family:
                        raise StopRequested(family)
        except ConsentError as e:
            self._set_status(m, "refused", error=e.detail)
            raise
        except StopRequested as e:
            self._set_status(m, "failed", error=f"stopped after {e} (DUBBING_STOP_AFTER test hook)")
            raise
        except Exception as e:
            logger.exception("Job %s failed", video_id)
            self._set_status(m, "failed", error=str(e))
            raise
        finally:
            self.adapters.unload_all()
            shutil.rmtree(work, ignore_errors=True)
        done = {v.language for v in m.variants}
        status = "succeeded" if set(m.target_languages) <= done else ("partial" if done else "failed")
        self._set_status(m, status, error=None)
        if progress:
            progress(None, None, 1.0)
        return m

    @staticmethod
    def _stage_reporter(progress: Progress | None, family: str, lang: str | None,
                        index: int, total: int):
        """What a stage calls with its own 0..1 progress; the job bar moves within it."""
        def report(fraction: float, detail: str | None = None) -> None:
            if progress:
                f = min(max(fraction, 0.0), 1.0)
                progress(family, lang, (index + f) / total, f, detail)
        return report

    @staticmethod
    def _family_finished(plan, index: int, family: str) -> bool:
        return index + 1 == len(plan) or plan[index + 1][0] != family

    def _release(self, family: str) -> None:
        """Free a model family before the next one loads."""
        a = self.adapters
        owners = {
            "transcribe": [a.asr],
            "translate": list(a.translators.values()),
            "voice": [a.voice],
            "lipsync": [a.lipsync],
        }.get(family, [])
        for adapter in owners:
            if adapter.loaded:
                adapter.unload()

    def _run_stage(self, m: DubbingManifest, ctx, family: str, lang: str | None) -> bool:
        record = find_record(m, family, lang)
        if self.is_done(record):
            return True
        record.status, record.error = "running", None
        record.started_at, record.finished_at = datetime.now(UTC), None
        self.manifests.write(m)
        t0 = time.monotonic()
        try:
            out = stages.RUNNERS[family](ctx, m, lang)
        except ConsentError as e:
            record.status, record.error = "failed", e.detail
            self.manifests.write(m)
            raise
        except Exception as e:
            logger.exception("Stage %s/%s failed for %s", family, lang, m.video_id)
            record.status, record.error = "failed", str(e)[:500]
            record.finished_at = datetime.now(UTC)
            record.seconds = round(time.monotonic() - t0, 3)
            self.manifests.write(m)
            return False
        record.status = "done"
        record.output_key, record.sha256, record.size_bytes = out.key, out.sha256, out.size
        record.model, record.model_revision, record.model_license = (
            out.model, out.revision, out.license)
        record.finished_at = datetime.now(UTC)
        record.seconds = round(time.monotonic() - t0, 3)
        self.manifests.write(m)
        return True

    def _set_status(self, m: DubbingManifest, status: str, error: str | None) -> None:
        m.status = status
        if error:
            m.warnings = [w for w in m.warnings if not w.startswith("error: ")]
            m.warnings.append(f"error: {error}")
        elif status in ("running", "succeeded"):
            m.warnings = [w for w in m.warnings if not w.startswith("error: ")]
        self.manifests.write(m)
