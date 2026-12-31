"""
Object Storage Abstraction (PRD Section 15.1 & 44).
Local storage for dev; S3/R2-compatible adapter ready for production credentials.
Private bucket path for certificate PDFs and return evidence photos.
"""
import json
import mimetypes
import os
import re
import uuid
from pathlib import Path
from django.conf import settings
from django.core import signing

ALLOWED_PRIVATE_FOLDERS = frozenset({"returns", "certificates"})
PRIVATE_FILENAME_RE = re.compile(r"^[a-f0-9]{32}\.(?:jpg|jpeg|png|webp|pdf)$")
PRIVATE_MEDIA_SIGNING_SALT = "mridu-sut-private-media-v1"
DEFAULT_PRIVATE_URL_TTL_SECONDS = 300


def parse_private_uri(uri: str) -> tuple[str, str]:
    """Validate and split private://<folder>/<filename>, blocking any path traversal."""
    if not isinstance(uri, str) or not uri.startswith("private://"):
        raise ValueError("Invalid private media URI.")
    rel = uri[len("private://"):]
    if "/" not in rel or rel.count("/") != 1 or "\\" in rel or ".." in rel:
        raise ValueError("Invalid private media path.")
    folder, filename = rel.split("/", 1)
    if folder not in ALLOWED_PRIVATE_FOLDERS or not PRIVATE_FILENAME_RE.match(filename):
        raise ValueError("Private media path is not allowed.")
    return folder, filename


def sign_private_media_token(uri: str, scope: str, actor_id: str) -> str:
    """Create a short-lived HMAC-signed token bound to one private URI, scope, and actor."""
    parse_private_uri(uri)
    if scope not in ("customer", "admin") or not actor_id:
        raise ValueError("Invalid signing scope or actor.")
    payload = json.dumps({"uri": uri, "scope": scope, "actor_id": str(actor_id)}, separators=(",", ":"))
    return signing.TimestampSigner(salt=PRIVATE_MEDIA_SIGNING_SALT).sign(payload)


def verify_private_media_token(token: str, max_age: int = DEFAULT_PRIVATE_URL_TTL_SECONDS) -> dict:
    """Verify HMAC signature and TTL; raises signing.SignatureExpired or signing.BadSignature."""
    if not token:
        raise signing.BadSignature("Missing token.")
    raw = signing.TimestampSigner(salt=PRIVATE_MEDIA_SIGNING_SALT).unsign(token, max_age=max_age)
    data = json.loads(raw)
    parse_private_uri(data.get("uri", ""))
    if data.get("scope") not in ("customer", "admin") or not data.get("actor_id"):
        raise signing.BadSignature("Malformed token payload.")
    return data


def _guess_content_type(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext in (".jpg", ".jpeg"):
        return "image/jpeg"
    if ext == ".png":
        return "image/png"
    if ext == ".webp":
        return "image/webp"
    if ext == ".pdf":
        return "application/pdf"
    guessed, _ = mimetypes.guess_type(filename)
    return guessed or "application/octet-stream"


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

    def read_private(self, uri: str) -> tuple[bytes, str]:
        folder, filename = parse_private_uri(uri)
        base = Path(settings.PRIVATE_MEDIA_ROOT).resolve()
        full_path = (base / folder / filename).resolve()
        if not full_path.is_relative_to(base):
            raise ValueError("Private media path escapes storage root.")
        if not full_path.is_file():
            raise FileNotFoundError("Private media file not found.")
        return full_path.read_bytes(), _guess_content_type(filename)

    def get_private_download_url(self, uri: str, expires_in: int = DEFAULT_PRIVATE_URL_TTL_SECONDS) -> str:
        raise NotImplementedError("Local storage serves private media via authenticated API proxy endpoints.")


class S3CompatibleObjectStorage:
    """S3 / Cloudflare R2 compatible object storage adapter (credentials via env)."""

    def __init__(
        self,
        bucket_name: str = "",
        region: str = "",
        endpoint_url: str = "",
        access_key_id: str = "",
        secret_access_key: str = "",
        cdn_base_url: str = "",
    ):
        self.bucket_name = (bucket_name or os.getenv("S3_BUCKET_NAME", "")).strip()
        self.region = (region or os.getenv("S3_REGION", "")).strip() or "auto"
        self.endpoint_url = (endpoint_url or os.getenv("S3_ENDPOINT_URL", "")).strip()
        self.access_key_id = (access_key_id or os.getenv("S3_ACCESS_KEY_ID", "")).strip()
        self.secret_access_key = (secret_access_key or os.getenv("S3_SECRET_ACCESS_KEY", "")).strip()
        self.cdn_base_url = (cdn_base_url or getattr(settings, "MEDIA_CDN_BASE_URL", "")).strip().rstrip("/")

        missing = [
            name
            for name, val in (
                ("S3_BUCKET_NAME", self.bucket_name),
                ("S3_ACCESS_KEY_ID", self.access_key_id),
                ("S3_SECRET_ACCESS_KEY", self.secret_access_key),
            )
            if not val
        ]
        if missing:
            raise RuntimeError(
                f"Missing required S3/R2 configuration: {', '.join(missing)}."
            )

        try:
            import boto3
        except ImportError as exc:
            raise RuntimeError(
                "boto3 is required when STORAGE_BACKEND=s3 or r2. Install boto3 before enabling object storage."
            ) from exc

        client_kwargs = {
            "region_name": self.region,
            "aws_access_key_id": self.access_key_id,
            "aws_secret_access_key": self.secret_access_key,
        }
        if self.endpoint_url:
            client_kwargs["endpoint_url"] = self.endpoint_url
        self.client = boto3.client("s3", **client_kwargs)

    def save(self, file_obj, folder: str, ext: str, private: bool = False) -> str:
        prefix = "private" if private else "public"
        filename = f"{uuid.uuid4().hex}{ext}"
        key = f"{prefix}/{folder.strip('/')}/{filename}" if private else f"{folder.strip('/')}/{filename}"
        content_type = getattr(file_obj, "content_type", None) or "application/octet-stream"
        extra_args = {"ContentType": content_type}
        self.client.upload_fileobj(file_obj, self.bucket_name, key, ExtraArgs=extra_args)
        if private:
            return f"private://{folder.strip('/')}/{filename}"
        if self.cdn_base_url and "localhost" not in self.cdn_base_url and "127.0.0.1" not in self.cdn_base_url:
            return f"{self.cdn_base_url}/{key}"
        if self.endpoint_url:
            return f"{self.endpoint_url.rstrip('/')}/{self.bucket_name}/{key}"
        return f"https://{self.bucket_name}.s3.{self.region}.amazonaws.com/{key}"

    def read_private(self, uri: str) -> tuple[bytes, str]:
        folder, filename = parse_private_uri(uri)
        key = f"private/{folder}/{filename}"
        obj = self.client.get_object(Bucket=self.bucket_name, Key=key)
        body = obj["Body"].read()
        content_type = obj.get("ContentType") or _guess_content_type(filename)
        return body, content_type

    def get_private_download_url(self, uri: str, expires_in: int = DEFAULT_PRIVATE_URL_TTL_SECONDS) -> str:
        folder, filename = parse_private_uri(uri)
        key = f"private/{folder}/{filename}"
        ttl = min(max(60, int(expires_in)), 900)
        return self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket_name, "Key": key},
            ExpiresIn=ttl,
        )


def get_object_storage():
    backend = getattr(settings, "STORAGE_BACKEND", "local").lower()
    if backend == "local":
        return LocalObjectStorage()
    if backend in ("s3", "r2"):
        return S3CompatibleObjectStorage()
    raise NotImplementedError(
        f"Storage backend '{backend}' is not supported. Use 'local', 's3', or 'r2'."
    )
