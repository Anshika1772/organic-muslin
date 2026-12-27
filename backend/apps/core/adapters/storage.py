"""
Object Storage Abstraction (PRD Section 15.1 & 44).
Local storage for dev; S3-compatible interface stub ready for production credentials.
Private bucket path for certificate PDFs and return evidence photos.
"""
import uuid
from pathlib import Path
from django.conf import settings


class LocalObjectStorage:
    def save(self, file_obj, folder: str, ext: str, private: bool = False) -> str:
        base = Path(settings.PRIVATE_MEDIA_ROOT if private else settings.MEDIA_ROOT)
        target_dir = base / folder
        target_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{uuid.uuid4().hex}{ext}"
        full_path = target_dir / filename
        with open(full_path, "wb+") as dest:
            for chunk in file_obj.chunks():
                dest.write(chunk)
        if private:
            return f"private://{folder}/{filename}"
        cdn = settings.MEDIA_CDN_BASE_URL.rstrip("/")
        return f"{cdn}/{folder}/{filename}"


def get_object_storage():
    backend = getattr(settings, "STORAGE_BACKEND", "local").lower()
    if backend == "local":
        return LocalObjectStorage()
    raise NotImplementedError(
        f"Storage backend '{backend}' requires S3 credentials (set STORAGE_BACKEND=local for dev)."
    )
