"""B2 object store for the dubbing flows (S3-compatible API via the shared,
user-agent-tagged boto3 client in `b2_client`).

Every write carries a `sha256` user-metadata entry so a later `head_object`
can prove a stage output is the one the manifest recorded (the resume rule).
`InMemoryStore` in tests implements the same methods.
"""

import hashlib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from botocore.exceptions import BotoCoreError, ClientError

from app.config import settings
from app.repo.b2_client import get_s3_client
from app.repo.b2_upload import generate_presigned_upload
from app.repo.list_cache import invalidate as _invalidate_list_cache

_CHUNK = 1024 * 1024


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass
class ObjectHead:
    key: str
    size: int
    content_type: str = "application/octet-stream"
    metadata: dict[str, str] = field(default_factory=dict)
    last_modified: datetime = field(default_factory=lambda: datetime.now(UTC))


class StoreError(RuntimeError):
    """A B2 call failed for a reason other than 'not found'."""


def _not_found(e: ClientError) -> bool:
    return e.response.get("Error", {}).get("Code", "") in ("404", "NoSuchKey", "NotFound")


class B2DubbingStore:
    """Thin, typed wrapper over the boto3 client for the app's own objects."""

    def __init__(self, client=None, bucket: str | None = None):
        self._client = client
        self._bucket = bucket

    @property
    def client(self):
        return self._client or get_s3_client()

    @property
    def bucket(self) -> str:
        return self._bucket or settings.b2_bucket_name

    def put_bytes(self, key: str, data: bytes, content_type: str,
                  metadata: dict[str, str] | None = None) -> str:
        digest = sha256_bytes(data)
        meta = {**(metadata or {}), "sha256": digest}
        try:
            self.client.put_object(Bucket=self.bucket, Key=key, Body=data,
                                   ContentType=content_type, Metadata=meta)
        except (ClientError, BotoCoreError) as e:
            raise StoreError(f"B2 put failed for '{key}': {e}") from e
        _invalidate_list_cache()
        return digest

    def put_file(self, key: str, path: str | Path, content_type: str,
                 metadata: dict[str, str] | None = None) -> tuple[str, int]:
        digest = sha256_file(path)
        size = Path(path).stat().st_size
        extra = {"ContentType": content_type, "Metadata": {**(metadata or {}), "sha256": digest}}
        try:
            self.client.upload_file(str(path), self.bucket, key, ExtraArgs=extra)
        except (ClientError, BotoCoreError) as e:
            raise StoreError(f"B2 upload failed for '{key}': {e}") from e
        _invalidate_list_cache()
        return digest, size

    def get_bytes(self, key: str) -> bytes:
        try:
            return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        except ClientError as e:
            if _not_found(e):
                raise FileNotFoundError(key) from e
            raise StoreError(f"B2 get failed for '{key}': {e}") from e
        except BotoCoreError as e:
            raise StoreError(f"B2 get failed for '{key}': {e}") from e

    def head_bytes(self, key: str, length: int) -> bytes | None:
        """First `length` bytes via a Range GET (magic-byte sniff); None if missing."""
        try:
            r = self.client.get_object(Bucket=self.bucket, Key=key, Range=f"bytes=0-{length - 1}")
            return r["Body"].read()
        except ClientError as e:
            if _not_found(e):
                return None
            raise StoreError(f"B2 range-get failed for '{key}': {e}") from e

    def download(self, key: str, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.client.download_file(self.bucket, key, str(target))
        except ClientError as e:
            if _not_found(e):
                raise FileNotFoundError(key) from e
            raise StoreError(f"B2 download failed for '{key}': {e}") from e
        except BotoCoreError as e:
            raise StoreError(f"B2 download failed for '{key}': {e}") from e
        return target

    def head(self, key: str) -> ObjectHead | None:
        try:
            r = self.client.head_object(Bucket=self.bucket, Key=key)
        except ClientError as e:
            if _not_found(e):
                return None
            raise StoreError(f"B2 head failed for '{key}': {e}") from e
        return ObjectHead(
            key=key, size=r["ContentLength"],
            content_type=r.get("ContentType", "application/octet-stream"),
            metadata={k.lower(): v for k, v in (r.get("Metadata") or {}).items()},
            last_modified=r["LastModified"],
        )

    def list(self, prefix: str) -> list[ObjectHead]:
        kwargs: dict = {"Bucket": self.bucket, "Prefix": prefix, "MaxKeys": 1000}
        out: list[ObjectHead] = []
        try:
            while True:
                r = self.client.list_objects_v2(**kwargs)
                out.extend(
                    ObjectHead(key=o["Key"], size=o["Size"], last_modified=o["LastModified"])
                    for o in r.get("Contents", [])
                )
                if not r.get("IsTruncated"):
                    return out
                kwargs["ContinuationToken"] = r["NextContinuationToken"]
        except (ClientError, BotoCoreError) as e:
            raise StoreError(f"B2 list failed for '{prefix}': {e}") from e

    def delete(self, key: str) -> None:
        try:
            self.client.delete_object(Bucket=self.bucket, Key=key)
        except (ClientError, BotoCoreError) as e:
            raise StoreError(f"B2 delete failed for '{key}': {e}") from e
        _invalidate_list_cache()

    def presign_get(self, key: str, expires_in: int, filename: str | None = None,
                    inline: bool = True) -> str:
        disposition = "inline" if inline else "attachment"
        params: dict = {"Bucket": self.bucket, "Key": key}
        if filename:
            enc = quote(filename, safe="")
            params["ResponseContentDisposition"] = (
                f"{disposition}; filename=\"{enc}\"; filename*=UTF-8''{enc}"
            )
        try:
            return self.client.generate_presigned_url("get_object", Params=params,
                                                      ExpiresIn=expires_in)
        except (ClientError, BotoCoreError) as e:
            raise StoreError(f"B2 presign failed for '{key}': {e}") from e

    def presign_put(self, key: str, content_type: str, size_bytes: int, expires_in: int) -> str:
        return generate_presigned_upload(key, content_type, size_bytes, expires_in)
