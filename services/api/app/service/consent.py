"""Speaker consent: create, read, revoke, and the gate every clone passes.

A consent record is evidence. Its statement, signer and reference checksum are
what each variant's provenance points at, so it is never edited: the only
change it accepts is revocation, which also deletes the reference sample so no
future job can clone the voice.
"""

import json
from datetime import UTC, datetime

from app.config import settings
from app.repo import dubbing_keys as keys
from app.repo.dubbing_store import sha256_bytes
from app.service.errors import ConflictError, ConsentError, DubbingError, NotFoundError
from app.service.upload import presign_put, validate_declared, verify_stored
from app.types import (
    ConsentRecord,
    ConsentRef,
    CreateSpeakerRequest,
    PresignUploadResponse,
    ReferenceUploadRequest,
    SpeakerSummary,
)


class ConsentService:
    def __init__(self, store):
        self._store = store

    # --- create -----------------------------------------------------------

    def presign_reference(self, req: ReferenceUploadRequest) -> PresignUploadResponse:
        ext = validate_declared(req.content_type, req.size_bytes, keys.REFERENCE_TYPES,
                                settings.max_reference_bytes)
        if self._store.head(keys.consent_key(req.speaker_id)) is not None:
            raise ConflictError(f"speaker {req.speaker_id} already exists; pick a new id",
                                code="speaker_exists")
        return presign_put(self._store, keys.reference_key(req.speaker_id, ext),
                           req.content_type, req.size_bytes)

    def create(self, req: CreateSpeakerRequest) -> ConsentRecord:
        statement, signer = req.consent_statement.strip(), req.signed_by.strip()
        if not statement:
            raise DubbingError("consent_statement must not be empty", code="consent_incomplete")
        if not signer:
            raise DubbingError("signed_by must not be empty", code="consent_incomplete")
        prefix = keys.consent_prefix(req.speaker_id)
        ext = req.reference_key.rsplit(".", 1)[-1]
        if req.reference_key != f"{prefix}reference.{ext}" or ext not in set(
            keys.REFERENCE_TYPES.values()
        ):
            raise DubbingError(f"reference_key must be {prefix}reference.<wav|mp3|m4a>",
                               code="bad_reference_key")
        if self._store.head(keys.consent_key(req.speaker_id)) is not None:
            raise ConflictError(f"speaker {req.speaker_id} already exists", code="speaker_exists")
        verify_stored(self._store, req.reference_key, keys.REFERENCE_TYPES,
                      settings.max_reference_bytes)
        reference = self._store.get_bytes(req.reference_key)
        record = ConsentRecord(
            speaker_id=req.speaker_id, display_name=req.display_name.strip(),
            consent_statement=statement, signed_by=signer, signed_at=req.signed_at,
            reference_key=req.reference_key, reference_sha256=sha256_bytes(reference),
            created_at=datetime.now(UTC),
        )
        self._write(record)
        return record

    def _write(self, record: ConsentRecord) -> str:
        body = json.dumps(record.model_dump(mode="json"), indent=2).encode()
        return self._store.put_bytes(keys.consent_key(record.speaker_id), body,
                                     "application/json", {"speaker-id": record.speaker_id})

    # --- read -------------------------------------------------------------

    def _read(self, speaker_id: str) -> tuple[ConsentRecord, bytes] | None:
        try:
            raw = self._store.get_bytes(keys.consent_key(speaker_id))
        except FileNotFoundError:
            return None
        return ConsentRecord.model_validate_json(raw), raw

    def get(self, speaker_id: str) -> ConsentRecord:
        found = self._read(keys.validate_slug(speaker_id, "speaker_id"))
        if found is None:
            raise NotFoundError(f"speaker {speaker_id} not found")
        return found[0]

    def list_speakers(self) -> list[SpeakerSummary]:
        out: list[SpeakerSummary] = []
        for head in self._store.list(keys.consents_prefix()):
            if not head.key.endswith("/consent.json"):
                continue
            speaker_id = head.key[len(keys.consents_prefix()) : -len("/consent.json")]
            found = self._read(speaker_id)
            if found is None:
                continue
            r = found[0]
            out.append(SpeakerSummary(
                speaker_id=r.speaker_id, display_name=r.display_name, signed_at=r.signed_at,
                revoked=r.revoked_at is not None, reference_key=r.reference_key,
            ))
        return sorted(out, key=lambda s: (s.revoked, s.speaker_id))

    # --- revoke -----------------------------------------------------------

    def revoke(self, speaker_id: str) -> ConsentRecord:
        record = self.get(speaker_id)
        if record.revoked_at is None:
            record.revoked_at = datetime.now(UTC)
            self._write(record)
        if self._store.head(record.reference_key) is not None:
            self._store.delete(record.reference_key)
        return record

    # --- the gate ---------------------------------------------------------

    def verify(self, speaker_id: str) -> ConsentRef:
        """Raise ConsentError unless the speaker's consent is usable right now.

        Runs before a job is queued and again at the start of the voice stage,
        before any voice model is loaded.
        """
        found = self._read(keys.validate_slug(speaker_id, "speaker_id"))
        if found is None:
            raise ConsentError(f"no consent record for speaker {speaker_id}",
                               code="consent_required")
        record, raw = found
        if record.revoked_at is not None:
            raise ConsentError(f"consent for speaker {speaker_id} was revoked",
                               code="consent_revoked")
        try:
            reference = self._store.get_bytes(record.reference_key)
        except FileNotFoundError:
            raise ConsentError(f"reference sample for {speaker_id} is missing",
                               code="consent_mismatch") from None
        if sha256_bytes(reference) != record.reference_sha256:
            raise ConsentError(f"reference sample for {speaker_id} does not match its record",
                               code="consent_mismatch")
        return ConsentRef(
            key=keys.consent_key(speaker_id), sha256=sha256_bytes(raw),
            reference_key=record.reference_key, reference_sha256=record.reference_sha256,
            signed_at=record.signed_at,
        )
