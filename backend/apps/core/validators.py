"""
Field validators enforcing PRD Section 32 (Customer & Admin forms).
All validation enforced server-side.
"""
import html
import re
from pathlib import Path
from django.core.validators import validate_email as django_validate_email
from django.core.exceptions import ValidationError as DjangoValidationError

COMMON_PASSWORDS = {
    "password", "password1", "password123", "1234567890", "12345678901",
    "qwerty1234", "qwertyuiop", "letmein123", "welcome123", "admin12345",
    "iloveyou12", "abc1234567", "0000000000", "1111111111", "organic123",
}

SKU_REGEX = re.compile(r"^OMD-[A-Z0-9]{2,6}-[A-Z0-9]{2,10}-[A-Z0-9]{2,10}-[A-Z0-9]{2,8}$")
SLUG_REGEX = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
E164_REGEX = re.compile(r"^\+[1-9]\d{6,14}$")
COUPON_REGEX = re.compile(r"^[A-Z0-9-]{4,30}$")
CERT_NUMBER_REGEX = re.compile(r"^[A-Za-z0-9\-/]{3,60}$")
URL_IN_TEXT_REGEX = re.compile(r"(https?://|www\.)", re.IGNORECASE)

POSTAL_PATTERNS = {
    "IN": re.compile(r"^\d{6}$"),
    "US": re.compile(r"^\d{5}(-\d{4})?$"),
    "GB": re.compile(r"^[A-Z]{1,2}\d[A-Z\d]?\s?\d[A-Z]{2}$", re.IGNORECASE),
    "CA": re.compile(r"^[A-Z]\d[A-Z]\s?\d[A-Z]\d$", re.IGNORECASE),
    "AU": re.compile(r"^\d{4}$"),
    "SG": re.compile(r"^\d{6}$"),
    "AE": re.compile(r"^[A-Z0-9\-\s]{0,12}$", re.IGNORECASE),
    "DE": re.compile(r"^\d{5}$"),
    "FR": re.compile(r"^\d{5}$"),
}

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_CERT_EXTENSIONS = {".pdf"}


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def validate_customer_email(email: str) -> str:
    normalized = normalize_email(email)
    if not normalized or len(normalized) > 254:
        raise ValueError("Enter a valid email address.")
    try:
        django_validate_email(normalized)
    except DjangoValidationError as exc:
        raise ValueError("Enter a valid email address.") from exc
    return normalized


def validate_password_strength(password: str, email: str = "") -> str:
    if not password or len(password) < 10 or len(password) > 128:
        raise ValueError("Use at least 10 characters and avoid common passwords.")
    low = password.lower()
    if low in COMMON_PASSWORDS:
        raise ValueError("Use at least 10 characters and avoid common passwords.")
    if email and low == email.strip().lower():
        raise ValueError("Use at least 10 characters and avoid common passwords.")
    return password


def normalize_phone(phone: str, country: str = "IN") -> str:
    raw = (phone or "").strip()
    cleaned = re.sub(r"[\s\-()]", "", raw)
    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]
    if not cleaned.startswith("+"):
        digits = re.sub(r"\D", "", cleaned)
        if country.upper() == "IN" and len(digits) == 10:
            cleaned = f"+91{digits}"
        elif country.upper() in ("US", "CA") and len(digits) == 10:
            cleaned = f"+1{digits}"
        elif country.upper() == "GB" and digits.startswith("0") and len(digits) == 11:
            cleaned = f"+44{digits[1:]}"
        elif len(digits) >= 7:
            cleaned = f"+{digits}"
    if not E164_REGEX.match(cleaned):
        raise ValueError("Enter a valid phone number.")
    return cleaned


def validate_postal_code(postal_code: str, country: str) -> str:
    code = (postal_code or "").strip().upper()
    cc = (country or "").strip().upper()
    if not code and cc != "AE":
        raise ValueError("Enter a valid postal code for this country.")
    pattern = POSTAL_PATTERNS.get(cc)
    if pattern and not pattern.match(code):
        raise ValueError("Enter a valid postal code for this country.")
    if len(code) > 12:
        raise ValueError("Enter a valid postal code for this country.")
    return code


def validate_sku(sku: str) -> str:
    value = (sku or "").strip().upper()
    if not SKU_REGEX.match(value):
        raise ValueError("SKU format is invalid (expected OMD-{CAT}-{STYLE}-{COLOUR}-{SIZE}).")
    return value


def validate_slug(slug: str) -> str:
    value = (slug or "").strip().lower()
    if not SLUG_REGEX.match(value):
        raise ValueError("Slug must contain lowercase letters, digits and hyphens only.")
    return value


def sanitize_plain_text(text: str, max_length: int = 250) -> str:
    if text is None:
        return ""
    stripped = re.sub(r"<[^>]+>", "", str(text)).strip()
    if len(stripped) > max_length:
        raise ValueError(f"Message is too long ({max_length} characters maximum).")
    return stripped


def sanitize_html_allowlist(content: str) -> str:
    """Safe allow-list HTML sanitization (PRD Section 32.2, 44)."""
    if not content:
        return ""
    try:
        import nh3
        return nh3.clean(
            content,
            tags={"p", "br", "strong", "em", "ul", "ol", "li", "h2", "h3", "h4", "blockquote", "a", "table", "thead", "tbody", "tr", "th", "td"},
            attributes={"a": {"href", "title"}},
        )
    except ImportError:
        # Strict fallback: strip script/style and escape remaining tags safely
        cleaned = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", content, flags=re.IGNORECASE | re.DOTALL)
        return html.escape(re.sub(r"<[^>]+>", "", cleaned))


def validate_review_text(text: str) -> str:
    cleaned = sanitize_plain_text(text, max_length=2000)
    if len(cleaned) < 20:
        raise ValueError("Write at least 20 characters. Links are not allowed.")
    if URL_IN_TEXT_REGEX.search(cleaned):
        raise ValueError("Write at least 20 characters. Links are not allowed.")
    return cleaned


def validate_upload_file(uploaded_file, kind: str = "image", max_mb: int = 8) -> str:
    ext = Path(uploaded_file.name).suffix.lower()
    if kind == "pdf":
        if ext not in ALLOWED_CERT_EXTENSIONS:
            raise ValueError("Upload the certificate as a PDF.")
        max_bytes = 10 * 1024 * 1024
        if uploaded_file.size > max_bytes:
            raise ValueError("PDF file must be under 10 MB.")
        header = uploaded_file.read(5)
        uploaded_file.seek(0)
        if not header.startswith(b"%PDF-"):
            raise ValueError("Invalid PDF file header.")
        return ext

    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError("Upload a JPG, PNG or WebP image.")
    if uploaded_file.size > max_mb * 1024 * 1024:
        raise ValueError(f"Upload a JPG, PNG or WebP image under {max_mb} MB.")
    header = uploaded_file.read(16)
    uploaded_file.seek(0)
    is_jpeg = header.startswith(b"\xff\xd8\xff")
    is_png = header.startswith(b"\x89PNG\r\n\x1a\n")
    is_webp = header[:4] == b"RIFF" and header[8:12] == b"WEBP"
    if not (is_jpeg or is_png or is_webp):
        raise ValueError("File type or size not allowed.")
    return ext
